"""ApexBot v2: scarcity-aware auction, climber-resistant pricing, and zero-overflow supply."""
from __future__ import annotations

from functools import lru_cache
import math
import statistics
from typing import Iterable

import numpy as np

from .engine import Engine
from .rules import java_round
from .strong_bot import StrongBot


def _customers_for_rating(engine: Engine, sid: int, rating_override: float | None = None) -> list[int]:
    """Expected customers per zone for store `sid`, optionally using `rating_override`."""
    my_rating = engine.store_rating[sid] if rating_override is None else rating_override
    out: list[int] = []
    for zid in engine.map.stores[sid].zone_ids:
        zone = engine.map.zones[zid]
        total = 0.0
        for s in zone.store_ids:
            if s == sid:
                total += my_rating
            elif engine.store_owner[s] != -1:
                total += engine.store_rating[s]
        out.append(java_round(zone.population * my_rating / total) if total > 0 else 0)
    return out


def _willing(engine: Engine, customers: list[int], price: float) -> int:
    """Total willing demand across `customers` at shelf `price`."""
    R = engine._reservation_price
    frac = max(0.0, 1.0 - price / R) if price > 0 else 1.0
    dpc = engine.rules.demand_per_customer
    return sum(java_round(java_round(c * dpc) * frac) for c in customers)


@lru_cache(maxsize=65536)
def _best_price_cached(R: float, dpc: float, customers: tuple[int, ...], unit_cost: float, cap: int) -> int:
    max_p = max(1, int(R))
    p = np.arange(1, max_p + 1)
    frac = np.maximum(0.0, 1.0 - p / R)
    base = np.array([java_round(c * dpc) for c in customers], dtype=np.float64)
    willing = np.floor(base[:, None] * frac + 0.5).sum(axis=0)
    return int(p[np.argmax((p - unit_cost) * np.minimum(willing, cap))])


def _best_price(engine: Engine, customers: list[int], unit_cost: float, cap: int) -> int:
    """Profit-maximizing integer price given customer counts, `unit_cost`, and `cap`."""
    return _best_price_cached(
        engine._reservation_price,
        engine.rules.demand_per_customer,
        tuple(customers),
        float(unit_cost),
        max(1, int(cap)),
    )


class ApexBot(StrongBot):
    """Competition bot with scarcity-aware auction, Δrating pricing, and carry-exact supply."""

    CFG = dict(
        buffer=1.12,
        timing="snipe",
        snipe_ms=1200,
        max_stores=2,
        first_max=0.72,
        working_cash_fraction=0.10,
        cycle=True,
    )

    def __init__(self, team_id: int, **over):
        super().__init__(team_id)
        unknown = set(over) - set(self.CFG)
        if unknown:
            raise TypeError(f"unknown settings {sorted(unknown)}")
        self.cfg = {**self.CFG, **over}
        self.avoid_teams: set[int] = set()
        self.open_bidding: bool = (self.cfg["timing"] == "open")
        self.reset()

    def reset(self) -> None:
        """Reset all per-game adaptive pricing and supplier state."""
        self._prev_rating: dict[int, float] = {}
        self._prev_price: dict[int, int] = {}
        self._prev_shielded: dict[int, bool] = {}
        self._zone_avg_est: dict[int, float] = {}
        self._observed_once: set[int] = set()
        self._bad_suppliers: dict[int, int] = {}

    def configure_open_bidding(self, no_snipe: bool = False, avoid_teams: Iterable[int] = ()) -> None:
        """Called by live_v6 on --no-snipe / --avoid-teams; preserves adaptive jump bidding."""
        self.open_bidding = bool(no_snipe)
        self.cfg["timing"] = "open" if no_snipe else "snipe"
        self.avoid_teams = set(avoid_teams)

    def set_open_bidding(self, no_snipe: bool = True, avoid_teams: Iterable[int] | None = None) -> None:
        """Enable/disable open bidding while keeping adaptive jump bidding intact."""
        self.open_bidding = bool(no_snipe)
        self.cfg["timing"] = "open" if no_snipe else "snipe"
        if avoid_teams is not None:
            self.avoid_teams = set(avoid_teams)

    def set_avoid_teams(self, team_ids: Iterable[int]) -> None:
        """Set team IDs whose active auction lead we never outbid."""
        self.avoid_teams = set(team_ids)

    # ----------------------------------------------------------------- auction

    @staticmethod
    def _store_value(engine: Engine, sid: int) -> float:
        store = engine.map.stores[sid]
        total = 0.0
        for zid in store.zone_ids:
            zone = engine.map.zones[zid]
            if zone.store_ids:
                total += zone.population / len(zone.store_ids)
        return total

    @staticmethod
    def _marginal_value(engine: Engine, sid: int, owned_zones: set[int]) -> float:
        store = engine.map.stores[sid]
        total = 0.0
        for zid in store.zone_ids:
            zone = engine.map.zones[zid]
            if zone.store_ids:
                weight = 0.35 if zid in owned_zones else 1.0
                total += weight * (zone.population / len(zone.store_ids))
        return total

    def _compute_cap(
        self,
        engine: Engine,
        sid: int,
        owned: set[int],
        owned_zones: set[int],
        store_vals: dict[int, float],
        has_any_2z: bool,
        max_2z_v: float,
        anchor_thresh: float,
        rem_total: int,
        rem_2z: int,
        rem_good_2z: int,
        rem_non_overlap_2z: int,
        progress: float,
        storeless: int,
        scarcity: float,
        balance: int,
        working_cap: int,
        h_scale: float,
    ) -> tuple[int, bool, bool, bool]:
        """Return `(cap, dnq_danger, last_chance, is_priority_store)` for `sid`."""
        start_bal = engine.starting_balance
        v = store_vals.get(sid, 0.0)
        zones = set(engine.map.stores[sid].zone_ids)
        is_2z = len(zones) >= 2
        rel_v = v / max(1.0, max_2z_v)
        scarce_lobby = scarcity < 1.75
        budget = max(0, balance - working_cap)

        if not owned:
            dnq_danger = rem_total <= storeless + 3
            last_chance = rem_total <= storeless
            if not has_any_2z:
                cap = min(int(self.cfg["first_max"] * start_bal * h_scale), int(v * 260 * h_scale), budget)
                if dnq_danger:
                    cap = max(cap, min(budget, int(v * 300 * h_scale), int(0.55 * start_bal * h_scale)))
                if last_chance:
                    cap = max(cap, max(0, balance - 5_000))
                return max(0, cap), dnq_danger, last_chance, True
            if is_2z:
                if v >= anchor_thresh or rem_good_2z < 2 or dnq_danger:
                    v_cap = max(int(v * 230 * h_scale), int(0.68 * start_bal * rel_v * h_scale))
                    cap = min(int(self.cfg["first_max"] * start_bal * h_scale), v_cap, budget)
                    if dnq_danger:
                        cap = max(cap, min(budget, int(v * 300 * h_scale), int(0.55 * start_bal * h_scale)))
                    if last_chance:
                        cap = max(cap, max(0, balance - 5_000))
                    return max(0, cap), dnq_danger, last_chance, (v >= anchor_thresh)
                return 0, dnq_danger, last_chance, False

            # 1-zone store while 0 owned
            if last_chance:
                return max(0, balance - 5_000), dnq_danger, last_chance, False
            if dnq_danger:
                cap = min(budget, int(v * 300 * h_scale), int(0.55 * start_bal * h_scale))
                return max(0, cap), dnq_danger, last_chance, False
            if scarce_lobby and rem_2z < max(2, storeless // 4):
                cap = min(budget, int(v * 260 * h_scale), int(0.45 * start_bal * h_scale))
                return max(0, cap), dnq_danger, last_chance, False
            if rem_2z >= 2:
                return 0, dnq_danger, last_chance, False
            return min(12_000, budget), dnq_danger, last_chance, False

        # Slot 2+ (at least 1 owned store)
        overlaps = bool(zones & owned_zones)
        mv = self._marginal_value(engine, sid, owned_zones)
        rel_mv = mv / max(1.0, max_2z_v)
        if is_2z and not overlaps:
            mv_cap = max(int(mv * 215 * h_scale), int(0.45 * start_bal * rel_mv * h_scale))
            cap = min(budget, int(0.54 * start_bal * h_scale), mv_cap)
            return max(0, cap), False, False, True
        if is_2z and overlaps:
            mult = 110 if (rem_non_overlap_2z >= 2 and progress < 0.70) else 155
            cap = min(budget, int(mv * mult * h_scale))
            return max(0, cap), False, False, False
        if (not is_2z) and not overlaps:
            if scarce_lobby:
                cap = min(budget, int(mv * 300 * h_scale), int(0.48 * start_bal * h_scale))
                return max(0, cap), False, False, True
            if rem_non_overlap_2z >= 2 and progress < 0.40:
                return min(budget, 8_000), False, False, False
            cap = min(budget, int(mv * 260 * h_scale), int(0.45 * start_bal * h_scale))
            return max(0, cap), False, False, False
        cap = min(budget, 4_000) if progress >= 0.80 else 0
        return max(0, cap), False, False, False

    def decide_auction(self, engine: Engine) -> tuple[int, int | None]:
        rounds = engine.open_rounds
        if not rounds:
            return 0, None
        passed = (rounds[0].store_id, None)
        team = engine.teams[self.team_id]
        owned = set(team.owned_stores)
        max_stores = min(int(self.cfg["max_stores"]), engine.max_stores_per_team)
        if len(owned) >= max_stores:
            return passed
        last = engine._last_bid_attempt.get(self.team_id)
        if last is not None and engine.now_ms - last < engine.rules.auction_bid_cooldown_ms:
            return passed

        eligible = [s for s in engine.map.stores if s.zone_ids]
        eligible_sids = {s.id for s in eligible}
        closed_sids = {r.store_id for r in engine.auction_rounds.values() if r.status == "CLOSED"} | {
            sid for sid in eligible_sids if engine.store_owner[sid] != -1
        }
        unclosed_sids = eligible_sids - closed_sids
        rem_total = len(unclosed_sids)
        progress = len(closed_sids) / max(1, len(eligible_sids))
        storeless = sum(1 for t in engine.teams.values() if not t.owned_stores and not t.disqualified)
        owned_zones = {zid for osid in owned for zid in engine.map.stores[osid].zone_ids}
        scarcity = len(engine.map.stores) / max(1, len(engine.teams))

        store_vals = {s.id: self._store_value(engine, s.id) for s in eligible}
        two_z_vals = [store_vals[s.id] for s in eligible if len(s.zone_ids) >= 2]
        has_any_2z = bool(two_z_vals)
        max_2z_v = max(two_z_vals) if two_z_vals else 1.0
        anchor_thresh = 0.85 * statistics.median(two_z_vals) if two_z_vals else 0.0
        rem_2z = sum(1 for sid in unclosed_sids if len(engine.map.stores[sid].zone_ids) >= 2)
        rem_good_2z = sum(
            1 for sid in unclosed_sids
            if len(engine.map.stores[sid].zone_ids) >= 2 and store_vals[sid] >= anchor_thresh
        )
        rem_non_overlap_2z = sum(
            1 for sid in unclosed_sids
            if len(engine.map.stores[sid].zone_ids) >= 2
            and not (set(engine.map.stores[sid].zone_ids) & owned_zones)
        )

        t_eff = max(120, engine.playing_ticks)
        h_scale = min(1.0, (t_eff / 250.0) ** 0.55)
        working_cap = max(8_000, int(self.cfg["working_cash_fraction"] * engine.starting_balance))
        balance = team.balance
        snipe_ms = int(self.cfg["snipe_ms"])

        best = None
        for auction in rounds:
            time_left_ms = auction.ends_at_ms - engine.now_ms
            if time_left_ms <= 0:
                continue
            high = auction.high_bid
            if high is not None and (high.team_id == self.team_id or high.team_id in self.avoid_teams):
                continue
            if not self.open_bidding and time_left_ms > snipe_ms:
                continue

            current_bid = high.amount if high else 0
            min_bid = max(engine.rules.auction_min_bid, current_bid + 1)
            sid = auction.store_id
            cap, dnq_danger, last_chance, is_priority = self._compute_cap(
                engine=engine,
                sid=sid,
                owned=owned,
                owned_zones=owned_zones,
                store_vals=store_vals,
                has_any_2z=has_any_2z,
                max_2z_v=max_2z_v,
                anchor_thresh=anchor_thresh,
                rem_total=rem_total,
                rem_2z=rem_2z,
                rem_good_2z=rem_good_2z,
                rem_non_overlap_2z=rem_non_overlap_2z,
                progress=progress,
                storeless=storeless,
                scarcity=scarcity,
                balance=balance,
                working_cap=working_cap,
                h_scale=h_scale,
            )
            cap = min(cap, engine.rules.auction_max_bid, balance)
            if cap < min_bid:
                continue

            if not self.open_bidding:
                if last_chance:
                    bid = cap
                else:
                    step = max(1, int(current_bid * 0.08) + 50)
                    bid = min(cap, max(min_bid, current_bid + step))
            else:
                if (
                    (last_chance and time_left_ms <= 2500)
                    or cap - current_bid <= max(1200, int(0.15 * cap))
                    or time_left_ms <= 2500
                ):
                    bid = cap
                elif dnq_danger or last_chance:
                    bid = min(cap, max(current_bid + 1, int(max(current_bid * 1.45 + 1500, 0.40 * cap))))
                else:
                    open_anchor_cap = int(0.58 * engine.starting_balance * h_scale)
                    step_cap = min(cap, open_anchor_cap) if (not owned and current_bid == 0) else cap
                    if is_priority and current_bid < 0.55 * step_cap:
                        bid = min(step_cap, max(current_bid + 1, int(max(current_bid * 1.45 + 1500, 0.55 * step_cap))))
                    elif current_bid < 0.35 * step_cap:
                        bid = min(step_cap, max(current_bid + 1, int(max(current_bid * 1.45 + 1500, 0.30 * step_cap))))
                    else:
                        bid = min(cap, current_bid + max(500, int((cap - current_bid) * 0.45)))

            bid = max(min_bid, min(cap, balance, int(bid)))
            key = (cap - current_bid, store_vals.get(sid, 0.0), cap)
            if best is None or key > best[0]:
                best = (key, sid, bid)

        return (best[1], best[2]) if best else passed

    # ----------------------------------------------------------------- playing

    def _is_monopoly(self, engine: Engine, sid: int) -> bool:
        return not any(
            engine.store_owner[s] not in (-1, self.team_id)
            for zid in engine.map.stores[sid].zone_ids
            for s in engine.map.zones[zid].store_ids
        )

    def _update_zone_avg(self, engine: Engine, sid: int, is_monopoly: bool) -> None:
        R = engine._reservation_price
        min_sup = engine._min_supplier_price
        if sid not in self._zone_avg_est:
            self._zone_avg_est[sid] = float(max(min_sup + 10, int(round(0.58 * R))))

        curr_rating = engine.store_rating[sid]
        min_r = engine.rules.min_rating + 0.001
        max_r = engine.rules.max_rating - 0.001
        prev_r = self._prev_rating.get(sid)
        prev_p = self._prev_price.get(sid, 0)
        if (
            prev_r is None
            or prev_p <= 0
            or self._prev_shielded.get(sid, False)
            or engine.store_stock[sid] <= 0
            or is_monopoly
            or not (min_r < curr_rating < max_r)
            or not (min_r < prev_r < max_r)
        ):
            return

        dr = curr_rating - prev_r
        fulfill_reward = (1.0 - engine.rules.fulfillment_target) * engine.rules.fulfillment_reward_scale
        price_adj = dr - fulfill_reward
        # Skip single-seller ticks where rival stockouts collapse zone_average to 0 (price_adj == 0).
        if abs(price_adj) < 1e-4 and prev_p < 0.96 * self._zone_avg_est[sid]:
            return

        delta_scale = max(1e-6, engine.rules.rating_delta_scale)
        denom = 1.0 - price_adj / delta_scale
        if 0.35 < denom < 2.5:
            inferred = max(min_sup * 0.5, min(R, prev_p / denom))
            if sid not in self._observed_once:
                self._zone_avg_est[sid] = inferred
                self._observed_once.add(sid)
            else:
                self._zone_avg_est[sid] = 0.45 * self._zone_avg_est[sid] + 0.55 * inferred

    def _choose_price(
        self,
        engine: Engine,
        sid: int,
        customers: list[int],
        unit_cost: float,
        available: int,
    ) -> tuple[int, int]:
        """Return `(chosen_price, base_target)` for store `sid`."""
        R = engine._reservation_price
        r_ceil = max(1, math.ceil(R))
        min_sup = engine._min_supplier_price
        shelf_cap = engine.map.stores[sid].shelf_capacity
        curr_rating = engine.store_rating[sid]
        ticks_left = engine.playing_ticks - engine.tick
        is_monopoly = self._is_monopoly(engine, sid)

        self._update_zone_avg(engine, sid, is_monopoly)
        p_opt = _best_price(engine, customers, unit_cost, shelf_cap)

        if is_monopoly or engine.playing_ticks <= 150:
            base_target = p_opt
        elif ticks_left <= 12:
            p_end = _best_price(engine, customers, float(min_sup), shelf_cap)
            base_target = max(min_sup + 2, p_end) if R > min_sup + 3 else p_end
        elif curr_rating >= 4.92:
            base_target = min(p_opt, int(math.floor(self._zone_avg_est[sid] * 1.065)))
            base_target = max(min(p_opt, min_sup + 6), base_target)
        elif self._zone_avg_est[sid] <= 0.48 * R and curr_rating < 4.5:
            # Climber price-war abort: hold margin rather than burning profit chasing dumpers.
            base_target = max(math.ceil(unit_cost) + 9, min(p_opt, int(0.52 * R)))
        else:
            undercut = 2.0 if (curr_rating < 3.6 and ticks_left > 120 and self._zone_avg_est[sid] > 0.54 * R) else 1.0
            base_target = int(math.floor(self._zone_avg_est[sid] - undercut))
            if (
                sid in self._prev_rating
                and self._prev_price.get(sid, 0) > 0
                and not self._prev_shielded.get(sid, False)
                and engine.store_stock[sid] > 0
            ):
                dr = curr_rating - self._prev_rating[sid]
                if dr < 0.0005:
                    base_target = min(base_target, self._prev_price[sid] - 1)
            floor_p = max(math.ceil(unit_cost) + 6, int(0.47 * R))
            ceil_p = max(floor_p, p_opt)
            base_target = max(floor_p, min(ceil_p, base_target))

        base_target = max(1, min(1_000_000, int(base_target)))

        if available <= 0:
            chosen = r_ceil
        else:
            chosen = base_target
            w_target = _willing(engine, customers, base_target)
            if available < 0.75 * w_target:
                p = base_target
                while p < r_ceil and _willing(engine, customers, p) > available:
                    p += 1
                chosen = p

        chosen = max(1, min(1_000_000, int(chosen)))
        return chosen, base_target

    def _offered_price(self, engine: Engine, supplier, reserved: list[int], tiers: list[int]) -> int:
        util = (engine.supplier_used_capacity[supplier.id] + reserved[supplier.id]) / max(
            1, supplier.capacity_per_tick
        )
        next_tier = next((p for p in tiers if p > supplier.price_per_unit), None)
        is_cheapest = supplier.price_per_unit <= engine._min_supplier_price
        if util > 0.88 and is_cheapest and next_tier is not None:
            return min(supplier.price_per_unit + 2, next_tier)
        if util > 0.72 and is_cheapest:
            premium = 1
        elif util > 0.85:
            premium = 1
        else:
            premium = 0
        if next_tier is None:
            return supplier.price_per_unit + premium
        cap_tier = next_tier if next_tier == supplier.price_per_unit + 1 else next_tier - 1
        return min(supplier.price_per_unit + premium, cap_tier)

    def _last_delivery(self, contract, ticks: int) -> int:
        if self.cfg["cycle"] and contract.duration_ticks >= 10 and contract.end_tick <= ticks - 1:
            return contract.end_tick - 1
        return contract.end_tick

    def _decide_supply(
        self,
        engine: Engine,
        store_targets: list[tuple[int, int, list[int]]],
        live: list,
        reserved: list[int],
    ) -> None:
        t, T = engine.tick, engine.playing_ticks
        ticks_left = T - t
        if ticks_left <= 2:
            return
        d_max = min(engine.max_duration_ticks(), ticks_left)
        if d_max < 2:
            return

        team = engine.teams[self.team_id]
        tiers = sorted({s.price_per_unit for s in engine.map.suppliers})
        horizon = min(T, t + d_max)
        penalty = engine.rules.contract_cancel_penalty_percent / 100.0

        needs: list[tuple[int, int, int, int, int]] = []
        for sid, base_target, customers_supply in store_targets:
            demand = _willing(engine, customers_supply, base_target)
            if demand <= 0:
                continue
            shelf = engine.map.stores[sid].shelf_capacity
            target_stock = min(shelf, math.ceil(demand * float(self.cfg["buffer"])))

            scheduled: dict[int, int] = {}
            for c in live:
                if c.store_id != sid:
                    continue
                first = c.start_tick + 1 if c.status == "ACTIVE" and c.start_tick is not None else t + 2
                last = min(horizon, self._last_delivery(c, T))
                for k in range(max(first, t + 1), last + 1):
                    scheduled[k] = scheduled.get(k, 0) + c.quantity_per_tick

            carry = engine.store_stock[sid]
            gaps: dict[int, int] = {}
            for k in range(t + 1, horizon + 1):
                avail = carry + scheduled.get(k, 0)
                if k >= t + 2:
                    gaps[k] = max(0, target_stock - avail)
                on_shelf = min(shelf, avail)
                sold_est = min(demand, on_shelf)
                carry = on_shelf - sold_est

            first_gap = gaps.get(t + 2, 0)
            incoming_t1 = scheduled.get(t + 1, 0)
            micro_thresh = max(5, int(0.08 * demand))
            if first_gap < micro_thresh and engine.store_stock[sid] + incoming_t1 >= demand:
                continue
            if first_gap <= 0:
                continue

            options: list[tuple[tuple[float, int], int, int]] = []
            for d in range(2, d_max + 1):
                end = t + d
                if end > T:
                    useful = range(t + 2, T + 1)
                    refunded = d - (T - (t + 1))
                elif self.cfg["cycle"] and d >= 10 and end <= T - 1:
                    useful = range(t + 2, end)
                    refunded = 2
                else:
                    useful = range(t + 2, end + 1)
                    refunded = 0
                if not useful or any(k not in gaps for k in useful):
                    continue
                quantity = min(gaps[k] for k in useful)
                if quantity < 0.6 * first_gap:
                    continue
                if engine.store_stock[sid] >= 0.40 * shelf:
                    quantity = min(quantity, math.ceil(demand * 1.06))
                if quantity < 1:
                    continue
                unit_mult = (d - (1.0 - penalty) * refunded) / len(useful)
                options.append(((round(unit_mult, 3), -d), d, quantity))

            if not options:
                continue
            options.sort()
            _, best_d, gap = options[0]

            cheapest_est = min(
                (
                    self._offered_price(engine, s, reserved, tiers)
                    for s in engine.map.suppliers
                    if self._bad_suppliers.get(s.id, -1) < t
                    and (s.capacity_per_tick - engine.supplier_used_capacity[s.id] - reserved[s.id]) >= 1
                ),
                default=engine._min_supplier_price + 1,
            )
            needs.append((sid, gap, best_d, base_target, cheapest_est))

        if not needs:
            return

        budget = int(team.balance * 0.94)
        total_ideal_cost = sum(gap * best_d * c_i for _, gap, best_d, _, c_i in needs)
        if total_ideal_cost <= budget:
            plans = [(sid, gap, best_d, base_target) for sid, gap, best_d, base_target, _ in needs]
        else:
            cost_per_tick = sum(gap * c_i for _, gap, _, _, c_i in needs)
            if cost_per_tick <= 0:
                return
            d_min = min(4, d_max)
            if budget >= d_min * cost_per_tick:
                shared_d = min(d_max, budget // cost_per_tick)
                scale = 1.0
            else:
                shared_d = d_min
                scale = budget / max(1, shared_d * cost_per_tick)
            if shared_d < 2:
                return
            plans = [
                (sid, int(gap * scale) if scale < 1.0 else gap, min(shared_d, best_d), base_target)
                for sid, gap, best_d, base_target, _ in needs
            ]

        live_count = len(live)
        for sid, remaining_qty, d, base_target in plans:
            if remaining_qty < 1:
                continue
            while remaining_qty > 0:
                if (
                    len(team.contracts) >= engine.rules.max_contracts_per_team
                    or live_count >= engine.rules.max_live_contracts_per_team
                ):
                    return
                candidates = []
                for s in engine.map.suppliers:
                    if self._bad_suppliers.get(s.id, -1) >= t:
                        continue
                    free_cap = s.capacity_per_tick - engine.supplier_used_capacity[s.id] - reserved[s.id]
                    if free_cap < 1:
                        continue
                    offered = self._offered_price(engine, s, reserved, tiers)
                    d_eff = d
                    if offered * d_eff >= base_target * (d_eff - 1):
                        if s.price_per_unit * d_eff < base_target * (d_eff - 1):
                            offered = s.price_per_unit
                        else:
                            continue
                    candidates.append((offered, free_cap < remaining_qty, -free_cap, s.id, s, free_cap, d_eff))

                if not candidates:
                    break
                candidates.sort()
                offered, _, _, _, supplier, free_cap, d_eff = candidates[0]
                take = min(remaining_qty, free_cap)
                if offered * take * d_eff > team.balance:
                    take = team.balance // (offered * d_eff)
                    if take < 1:
                        break
                cid = engine.sign_contract(self.team_id, sid, supplier.id, int(take), int(offered), int(d_eff))
                if cid is None:
                    break
                reserved[supplier.id] += take
                remaining_qty -= take
                live_count += 1

    def act_playing(self, engine: Engine) -> None:
        team = engine.teams[self.team_id]
        if not team.owned_stores:
            return
        t, T = engine.tick, engine.playing_ticks

        for c in list(team.contracts.values()):
            if c.id >= 10**12:
                continue
            if c.status == "QUEUED" and t > c.submitted_tick:
                if engine.cancel_contract(self.team_id, c.id) is not None:
                    self._bad_suppliers[c.supplier_id] = t + 2
            elif (
                self.cfg["cycle"]
                and c.status == "ACTIVE"
                and c.duration_ticks >= 10
                and c.end_tick - 1 == t
                and c.end_tick <= T - 1
            ):
                engine.cancel_contract(self.team_id, c.id)

        live = [c for c in team.contracts.values() if c.status in ("QUEUED", "ACTIVE")]
        reserved = [0] * len(engine.map.suppliers)
        for c in live:
            if c.status == "QUEUED":
                reserved[c.supplier_id] += c.quantity_per_tick

        R = engine._reservation_price
        store_targets: list[tuple[int, int, list[int]]] = []
        for sid in sorted(team.owned_stores):
            customers = _customers_for_rating(engine, sid)
            curr_rating = engine.store_rating[sid]
            eff_rating = max(3.0, curr_rating) if curr_rating < 2.0 else curr_rating
            customers_supply = customers if eff_rating == curr_rating else _customers_for_rating(
                engine, sid, rating_override=eff_rating
            )

            store_live = [c for c in live if c.store_id == sid]
            if store_live:
                total_q = sum(c.quantity_per_tick for c in store_live)
                unit_cost = sum(c.offered_price * c.quantity_per_tick for c in store_live) / max(1, total_q)
            else:
                unit_cost = float(engine._min_supplier_price)

            arriving = sum(
                c.quantity_per_tick
                for c in store_live
                if c.status == "ACTIVE" and c.start_tick is not None and c.start_tick < t + 1 <= self._last_delivery(c, T)
            )
            available = engine.store_stock[sid] + arriving
            chosen, base_target = self._choose_price(engine, sid, customers, unit_cost, available)

            if chosen != engine.store_price[sid]:
                engine.set_price(self.team_id, sid, int(chosen))

            self._prev_rating[sid] = curr_rating
            self._prev_price[sid] = int(chosen)
            self._prev_shielded[sid] = chosen >= R
            store_targets.append((sid, base_target, customers_supply))

        self._decide_supply(engine, store_targets, live, reserved)
