"""ApexBot v3: kappa-ramp hybrid pricing, zero-QUEUED supply, and live timed sniping."""
from __future__ import annotations

from functools import lru_cache
import json
import math
from pathlib import Path
import statistics
from typing import Iterable

import numpy as np

from .engine import AUCTION, Engine
from .rules import java_round
from .strong_bot import StrongBot

_TEAM_PROFILES: dict | None = None


def _load_team_profiles() -> dict:
    """Load cached team bid profiles from team_profiles.json next to this file."""
    global _TEAM_PROFILES
    if _TEAM_PROFILES is None:
        try:
            data = json.loads(Path(__file__).with_name("team_profiles.json").read_text())
            _TEAM_PROFILES = data["teams"]
        except (OSError, ValueError, KeyError):
            _TEAM_PROFILES = {}
    return _TEAM_PROFILES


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


def must_win_amount(balance: int, current_high: int, last_round: bool, floor: int = 10_000) -> int:
    """Insurance bid when we own no store near auction end: outbid by max(1000, 15%), or everything on the last round."""
    if last_round:
        return balance - 5_000
    return min(balance - 5_000, max(current_high + max(1_000, int(0.15 * current_high)), floor))


_V2 = True  # live-auction v2: bigger first-store cap on top 2-zone stores, firmer last-stage bids
_CAPF = 0.70  # sim: 0.5/0.6/0.7 -> calibrated rank 3.75/3.67/3.33 (baseline 2.42)


class ApexBot(StrongBot):
    """Competition bot with live timed sniping, kappa-ramp pricing, and zero-QUEUED supply."""

    CFG = dict(
        buffer=1.07,
        # Sim sweeps: cap 2.0/x1.15 cost ~3 ranks; 1.25/x1.05 halves stockouts at rank parity.
        stock_mult_max=1.25,
        stock_mult_up=1.05,
        timing="snipe",
        snipe_ms=1200,
        max_stores=2,
        first_max=0.85,
        working_cash_fraction=0.10,
        cycle=True,
    )
    live_auction = False

    def __init__(self, team_id: int, **over):
        super().__init__(team_id)
        unknown = set(over) - set(self.CFG)
        if unknown:
            raise TypeError(f"unknown settings {sorted(unknown)}")
        self.cfg = {**self.CFG, **over}
        self.avoid_teams: set[int] = set()
        self.open_bidding: bool = (self.cfg["timing"] == "open")
        self.live_auction: bool = False
        self.reset()

    def reset(self) -> None:
        """Reset all per-game adaptive pricing, supplier, and auction-tracking state."""
        self._prev_rating: dict[int, float] = {}
        self._prev_price: dict[int, int] = {}
        self._prev_shielded: dict[int, bool] = {}
        self._zone_avg_est: dict[int, float] = {}
        self._observed_once: set[int] = set()
        self._recovering_rating: dict[int, bool] = {}
        self._bad_suppliers: dict[int, int] = {}
        self._looked: set[tuple[int, str, int]] = set()
        self._last_seen_now_ms: int | None = None
        self._est_step_ms: int = 1000
        self._stock_mult: dict[int, float] = {}
        self._last_demand: dict[int, int] = {}
        self._prev_avail: dict[int, int] = {}
        self._surplus_run: dict[int, int] = {}

    def prepare(self, engine: Engine, client=None) -> None:
        """Enable 2-stage live timed sniping when invoked by the live client."""
        if client is not None:
            self.live_auction = True

    def configure_open_bidding(self, no_snipe: bool = False, avoid_teams: Iterable[int] = ()) -> None:
        """Called by live_v6 / play_live; enables live timed sniping and updates avoid_teams."""
        self.live_auction = True
        self.open_bidding = bool(no_snipe)
        self.cfg["timing"] = "open" if no_snipe else "snipe"
        self.avoid_teams = set(avoid_teams)

    def set_open_bidding(self, no_snipe: bool = True, avoid_teams: Iterable[int] | None = None) -> None:
        """Enable/disable open bidding while keeping live_auction and jump bidding intact."""
        self.open_bidding = bool(no_snipe)
        self.cfg["timing"] = "open" if no_snipe else "snipe"
        if avoid_teams is not None:
            self.avoid_teams = set(avoid_teams)

    def set_avoid_teams(self, team_ids: Iterable[int]) -> None:
        """Set team IDs whose active auction lead we never outbid."""
        self.avoid_teams = set(team_ids)

    # ----------------------------------------------------------------- auction

    def wake_in(self, engine: Engine) -> float:
        """Poll at 30ms during live auctions so 2-stage snipe windows hit reliably."""
        return 0.03 if self.live_auction and engine.phase == AUCTION and engine.open_rounds else 0.2

    @staticmethod
    def _live_stage(engine: Engine, r) -> str | None:
        """Return `"step"`, `"last"`, `"fallback"` (coarse/no deadline), or `None`."""
        left = r.ends_at_ms - engine.now_ms
        if r.ends_at_ms <= 0 or left > 20_000:
            return "fallback"
        if left <= 0:
            return None
        if left <= 240:
            return "last"
        if 820 <= left <= 1300:
            return "step"
        return None

    def _rival_threat(self, engine: Engine) -> int:
        """Max remaining bid capacity across non-disqualified rival teams."""
        names = getattr(self, "rival_names", None) or {}
        profiles = _load_team_profiles()
        own_names = ("Echipa 13", "Echipa 14", "Sniper", "Q Jumper", "Rival Leader")
        top = 0
        for tid, tm in engine.teams.items():
            if (
                tid == self.team_id
                or tm.disqualified
                or len(tm.owned_stores) >= engine.max_stores_per_team
                or tid in self.avoid_teams
                or names.get(tid) in own_names
            ):
                continue
            limit = int(tm.balance)
            known = profiles.get(names.get(tid))
            if known and known.get("games", 0) >= 3:
                cap = int(known["max_bid"]) if known.get("fixed") else int(known["max_bid"] * 1.03)
                limit = min(limit, cap)
            top = max(top, limit)
        return top

    def auction_due(self, engine: Engine) -> bool:
        """True when cooldown is clear and a live-auction stage has an unseen high-bid state."""
        last = engine._last_bid_attempt.get(self.team_id)  # noqa: SLF001
        cooldown = max(560, engine.rules.auction_bid_cooldown_ms) if self.live_auction else engine.rules.auction_bid_cooldown_ms
        if last is not None and engine.now_ms - last < cooldown:
            return False
        if not self.live_auction:
            return True
        due = False
        for r in engine.open_rounds:
            if r.high_bid and (r.high_bid.team_id == self.team_id or r.high_bid.team_id in self.avoid_teams):
                continue
            stage = self._live_stage(engine, r)
            if stage is None:
                continue
            key = (r.id, stage, r.high_bid.amount if r.high_bid else 0)
            if key not in self._looked:
                self._looked.add(key)
                due = True
        return due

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
                weight = 0.20 if zid in owned_zones else 1.0
                total += weight * (zone.population / len(zone.store_ids))
        return total

    def _compute_cap(
        self,
        engine: Engine,
        sid: int,
        owned: set[int],
        owned_zones: set[int],
        store_vals: dict[int, float],
        unclosed_sids: set[int],
        has_any_2z: bool,
        max_v: float,
        top3_v: float,
        good_v: float,
        median_2z_v: float,
        is_flat: bool,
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
        first_max = float(self.cfg["first_max"])
        v = store_vals.get(sid, 0.0)
        zones = set(engine.map.stores[sid].zone_ids)
        is_2z = len(zones) >= 2
        scarce_lobby = scarcity < 1.75
        budget = max(0, balance - working_cap)
        is_mega_map = max_v >= 1.8 * max(1.0, good_v)

        if not owned:
            dnq_danger = rem_total <= storeless + 3
            last_chance = rem_total <= storeless and progress >= 0.25  # never in the first rounds

            def _apply_dnq_floors(cap_val: int) -> int:
                if dnq_danger:
                    cap_val = max(cap_val, min(budget, int(v * 300 * h_scale), int(0.55 * start_bal * h_scale)))
                if last_chance:
                    cap_val = max(cap_val, max(0, balance - 5_000))
                return max(0, cap_val)

            if not has_any_2z:
                if rem_total > storeless + 4 and any(
                    store_vals[rem_sid] >= 1.45 * v for rem_sid in unclosed_sids if rem_sid != sid
                ):
                    return 0, dnq_danger, last_chance, False
                cap = min(int(first_max * start_bal * h_scale), int(v * 260 * h_scale), budget)
                return _apply_dnq_floors(cap), dnq_danger, last_chance, True

            late = progress >= 2 / 3 or rem_good_2z == 0
            if _V2 and is_2z and sid in getattr(self, "_top2z", ()):
                cap = min(budget, int(_CAPF * start_bal * h_scale), int(v * 330 * h_scale))
                return _apply_dnq_floors(cap), dnq_danger, last_chance, True
            if v >= good_v or (is_2z and v >= 0.82 * median_2z_v):
                # Skip-for-far-better: save Slot 1 for elite/multizone (6z/7z) anchors when safe.
                if rem_total > storeless + 4 and any(
                    store_vals[rem_sid] >= 1.45 * v for rem_sid in unclosed_sids if rem_sid != sid
                ):
                    if _V2 and not late:
                        return 0, dnq_danger, last_chance, False
                    has_mega_ahead = any(
                        store_vals[rem_sid] >= 1.60 * v for rem_sid in unclosed_sids if rem_sid != sid
                    )
                    if has_mega_ahead and rem_2z < storeless and v >= min(0.38 * max_v, 0.65 * good_v):
                        return min(budget, int(0.08 * start_bal * h_scale)), dnq_danger, last_chance, False
                    return 0, dnq_danger, last_chance, False
                if v >= top3_v and not is_flat and is_2z:
                    cap = min(budget, int(first_max * start_bal * h_scale), int(v * 330 * h_scale))
                    return _apply_dnq_floors(cap), dnq_danger, last_chance, True
                max_f = min(first_max, 0.68) if is_flat else min(first_max, 0.76)
                cap = min(budget, int(max_f * start_bal * h_scale), int(v * 280 * h_scale))
                return _apply_dnq_floors(cap), dnq_danger, last_chance, True

            # Non-good stores (< good_v) while 0 owned
            if last_chance:
                return max(0, balance - 5_000), dnq_danger, last_chance, False
            if dnq_danger:
                cap = min(budget, int(v * 300 * h_scale), int(0.55 * start_bal * h_scale))
                return max(0, cap), dnq_danger, last_chance, False
            if is_2z and (rem_good_2z < 2 or rem_total <= max(10, storeless + 2)):
                max_f = min(first_max, 0.76)
                cap = min(budget, int(max_f * start_bal * h_scale), int(v * 280 * h_scale))
                return max(0, cap), dnq_danger, last_chance, True
            if scarce_lobby and rem_2z < max(2, storeless // 4) and rem_total <= max(10, int(1.2 * storeless)):
                cap = min(budget, int(v * 260 * h_scale), int(0.45 * start_bal * h_scale))
                return max(0, cap), dnq_danger, last_chance, False
            # Cheap Slot 1 backup: win an uncontested decent store for <= 8% cash, saving ~92k+ for Slot 2.
            backup_thresh = min(0.38 * max_v, 0.65 * good_v)
            if v >= backup_thresh and rem_2z < storeless and (late or not _V2):
                return min(budget, int(0.08 * start_bal * h_scale)), dnq_danger, last_chance, False
            if rem_2z >= 2:
                return 0, dnq_danger, last_chance, False
            return min(12_000, budget), dnq_danger, last_chance, False

        # Slot 2+ (at least 1 owned store)
        overlaps = bool(zones & owned_zones)
        mv = self._marginal_value(engine, sid, owned_zones)
        first_good = max(store_vals.get(s, 0.0) for s in owned) >= good_v
        first_mega = (not is_mega_map) or (max(store_vals.get(s, 0.0) for s in owned) >= 0.75 * max_v)

        if not first_good:
            if overlaps:
                if rem_total <= 3:
                    last_budget = max(budget, balance - 8_000)
                    cap = min(last_budget, int(0.35 * start_bal * h_scale), int(mv * 160 * h_scale))
                    return max(0, cap), False, False, False
                return 0, False, False, False

            # Hold out when a much larger non-overlapping store (e.g. 6z/7z mega) remains.
            hold_thresh = 4 if is_mega_map else max(8, storeless + 2)
            if rem_total > hold_thresh and any(
                store_vals[r] >= 1.55 * v and not (set(engine.map.stores[r].zone_ids) & owned_zones)
                for r in unclosed_sids
                if r != sid
            ):
                return 0, False, False, False

            slot2_budget = max(budget, balance - 8_000) if rem_total <= 3 else budget
            if v >= good_v:
                cap = min(slot2_budget, int(first_max * start_bal * h_scale), int(mv * 340 * h_scale))
                return max(0, cap), False, False, True

            rem_non_overlap_good = sum(
                1 for r in unclosed_sids
                if store_vals[r] >= good_v and not (set(engine.map.stores[r].zone_ids) & owned_zones)
            )
            if rem_non_overlap_good == 0 or rem_total <= max(8, storeless + 2):
                rel = min(1.0, mv / max(1.0, good_v))
                mult = 320 if rem_total <= 3 else 280
                cap = min(slot2_budget, int(0.50 * start_bal * rel * h_scale), int(mv * mult * h_scale))
                if balance >= 5_000:
                    cap = max(cap, min(800, balance - 4_200))
                return max(0, cap), False, False, False
            return 0, False, False, False

        # first_good is True (Slot 1 was a good/elite anchor)
        if overlaps:
            if rem_non_overlap_2z >= 1 and progress < 0.75 and not scarce_lobby:
                return 0, False, False, False
            if rem_total <= 3:
                last_budget = max(budget, balance - 8_000)
                cap = min(last_budget, int(0.25 * start_bal * h_scale), int(mv * 155 * h_scale))
                return max(0, cap), False, False, False
            if is_2z:
                mult = 110 if (rem_non_overlap_2z >= 1 and progress < 0.75) else 155
                cap = min(budget, int(mv * mult * h_scale))
                return max(0, cap), False, False, False
            cap = min(budget, 4_000) if progress >= 0.80 else 0
            return max(0, cap), False, False, False

        # Non-overlapping Slot 2 after a good Slot 1
        slot2_budget = max(budget, balance - 8_000) if rem_total <= 3 else budget
        if is_mega_map and not first_mega and v >= 0.75 * max_v:
            cap = min(slot2_budget, int(first_max * start_bal * h_scale), int(mv * 340 * h_scale))
            return max(0, cap), False, False, True

        if rem_total > 24 and not scarce_lobby:
            cap = min(budget, int(0.06 * start_bal * h_scale))
            is_prio = False
        elif rem_total <= 3:
            cap = min(slot2_budget, int(0.45 * start_bal * h_scale), int(mv * 320 * h_scale))
            is_prio = is_2z and v >= good_v and cap > 8_000
        else:
            cap = min(budget, int(0.45 * start_bal * h_scale), int(mv * 240 * h_scale))
            is_prio = is_2z and v >= good_v and cap > 8_000
            if _V2 and not is_2z and progress < 0.8:
                zid = next(iter(zones))
                strong = sum(1 for o in engine.map.zones[zid].store_ids if engine.store_owner[o] not in (-1, self.team_id))
                if strong >= 3:
                    cap = min(cap, int(0.06 * start_bal * h_scale))
                    is_prio = False

        # g5 micro-bargain stealer: steal uncontested non-overlapping stores for <= $800 even if budget == 0.
        if balance >= 5_000:
            micro = min(800, balance - 4_200)
            if micro > cap:
                cap = micro
                is_prio = False

        return max(0, cap), False, False, is_prio

    def decide_auction(self, engine: Engine) -> tuple[int, int | None]:
        if self._last_seen_now_ms is not None:
            dt = engine.now_ms - self._last_seen_now_ms
            if 0 < dt < 2000:
                self._est_step_ms = min(self._est_step_ms, dt)
        self._last_seen_now_ms = engine.now_ms

        rounds = engine.open_rounds
        if not rounds:
            return 0, None
        passed = (rounds[0].store_id, None)
        team = engine.teams[self.team_id]
        owned = set(team.owned_stores)
        max_stores = min(int(self.cfg["max_stores"]), engine.max_stores_per_team)
        if len(owned) >= max_stores:
            return passed
        last = engine._last_bid_attempt.get(self.team_id)  # noqa: SLF001
        cooldown = max(560, engine.rules.auction_bid_cooldown_ms) if self.live_auction else engine.rules.auction_bid_cooldown_ms
        if last is not None and engine.now_ms - last < cooldown:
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
        all_vals_desc = sorted(store_vals.values(), reverse=True)
        max_v = all_vals_desc[0] if all_vals_desc else 0.0
        top3_v = all_vals_desc[2] if len(all_vals_desc) >= 3 else max_v
        good_v = all_vals_desc[int(0.25 * (len(all_vals_desc) - 1))] if all_vals_desc else 0.0

        two_z_vals = [store_vals[s.id] for s in eligible if len(s.zone_ids) >= 2]
        has_any_2z = bool(two_z_vals)
        median_2z_v = statistics.median(two_z_vals) if two_z_vals else 0.0
        anchor_thresh = 0.82 * median_2z_v

        max_rem_v = max((store_vals[s] for s in unclosed_sids), default=1.0)
        alike_count = sum(1 for s in unclosed_sids if store_vals[s] >= 0.88 * max_rem_v)
        is_flat = alike_count >= 5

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

        rival_caps = [
            tm.balance
            for tm in engine.teams.values()
            if tm.id != self.team_id
            and tm.id not in self.avoid_teams
            and not tm.disqualified
            and len(tm.owned_stores) < engine.max_stores_per_team
        ]

        t_eff = max(120, engine.playing_ticks)
        h_scale = min(1.0, (t_eff / 250.0) ** 0.55)
        working_cap = max(8_000, int(self.cfg["working_cash_fraction"] * engine.starting_balance))
        is_open = self.open_bidding or self.cfg.get("timing") == "open"
        balance = team.balance
        fine_clock = (not self.live_auction) and (not is_open) and (self._est_step_ms <= 100)
        if not self.live_auction and not is_open:
            if fine_clock:
                snipe_ms = min(int(self.cfg["snipe_ms"]), max(150, int(self._est_step_ms * 2.5)))
            else:
                snipe_ms = min(int(self.cfg["snipe_ms"]), max(350, int(self._est_step_ms * 1.15)))
        else:
            snipe_ms = int(self.cfg["snipe_ms"])

        if _V2:
            two_z = sorted((s.id for s in eligible if len(s.zone_ids) >= 2), key=lambda i: -store_vals[i])
            self._top2z = set(two_z[:5])
        must_win = None
        if not owned and progress >= 0.25 and (rem_total <= 3 or progress >= 0.85):
            # Guarantee at least one store: never finish the auction storeless because caps were too low.
            for auction in rounds:
                left = auction.ends_at_ms - engine.now_ms
                high = auction.high_bid
                if (auction.ends_at_ms > 0 and left <= 0) or (high is not None and high.team_id == self.team_id):
                    continue
                if self.live_auction:
                    if self._live_stage(engine, auction) not in ("last", "fallback"):
                        continue
                elif auction.ends_at_ms > 0 and left > 2500:
                    continue
                cur = high.amount if high else 0
                amt = min(must_win_amount(balance, cur, rem_total <= 1), engine.rules.auction_max_bid, balance)
                if amt >= max(engine.rules.auction_min_bid, cur + 1):
                    must_win = (auction.store_id, int(amt), cur)
                    break
        best = None
        for auction in rounds:
            time_left_ms = auction.ends_at_ms - engine.now_ms
            if auction.ends_at_ms > 0 and time_left_ms <= 0:
                continue
            high = auction.high_bid
            if high is not None and (high.team_id == self.team_id or high.team_id in self.avoid_teams):
                continue

            if self.live_auction:
                stage = self._live_stage(engine, auction)
                if stage is None:
                    continue
                if stage == "fallback" and auction.ends_at_ms > 0 and not is_open and time_left_ms > snipe_ms:
                    continue
            else:
                stage = None
                if not is_open and auction.ends_at_ms > 0 and time_left_ms > snipe_ms:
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
                unclosed_sids=unclosed_sids,
                has_any_2z=has_any_2z,
                max_v=max_v,
                top3_v=top3_v,
                good_v=good_v,
                median_2z_v=median_2z_v,
                is_flat=is_flat,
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

            # Rival-cash ceiling: never overpay broke or full rivals.
            if not rival_caps or max(rival_caps) <= 0:
                cap = min(cap, max(current_bid + 1, min_bid))
            else:
                cap = min(cap, max(current_bid + 1, max(rival_caps) + 100))

            cap = min(cap, engine.rules.auction_max_bid, balance)
            if cap < min_bid:
                continue

            is_top3_anchor = (not owned) and (store_vals.get(sid, 0.0) >= top3_v)
            seal_bid = is_priority or rem_total <= 3 or last_chance
            if stage == "step":
                if is_top3_anchor or last_chance:
                    continue
                bid = min(cap, max(min_bid, current_bid + 1200) if current_bid > 0 else min_bid)
            elif stage == "last":
                if last_chance or rem_total <= 2:
                    bid = cap
                elif _V2 and (is_priority or is_top3_anchor):
                    bid = min(cap, max(min_bid, int(current_bid * 1.3), current_bid + 5000, self._rival_threat(engine) + 1))
                elif is_top3_anchor:
                    bid = min(cap, max(min_bid, current_bid + 2500, self._rival_threat(engine) + 1))
                else:
                    bid = min(cap, max(min_bid, current_bid + 2500, int(current_bid * 1.08) + 300))
            elif not is_open:
                if fine_clock:
                    if last_chance:
                        bid = cap
                    else:
                        bid = min(cap, max(min_bid, current_bid + 1500, int(current_bid * 1.05) + 100))
                elif seal_bid:
                    bid = cap
                else:
                    step = max(1, int(current_bid * 0.08) + 50)
                    bid = min(cap, max(min_bid, current_bid + step))
            else:
                near_end = auction.ends_at_ms > 0 and time_left_ms <= 2500
                if cap <= 8_000 and not dnq_danger and not last_chance:
                    step = max(1, int(current_bid * 0.08) + 50)
                    bid = min(cap, min_bid if current_bid == 0 else current_bid + step)
                elif (
                    near_end
                    or cap - current_bid <= max(1200, int(0.15 * cap))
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

        if must_win and (not best or best[2] <= must_win[2]):  # normal strategy cannot win this round
            return must_win[0], must_win[1]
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
        inc_active: int = 0,
    ) -> tuple[int, int]:
        """Return `(chosen_price, base_target)` for store `sid`."""
        R = engine._reservation_price
        r_ceil = max(1, math.ceil(R))
        min_sup = engine._min_supplier_price
        shelf_cap = engine.map.stores[sid].shelf_capacity
        curr_rating = engine.store_rating[sid]
        T = engine.playing_ticks
        ticks_left = T - engine.tick
        is_monopoly = self._is_monopoly(engine, sid)

        self._update_zone_avg(engine, sid, is_monopoly)
        p_opt = _best_price(engine, customers, unit_cost, shelf_cap)

        if curr_rating < 2.85:
            self._recovering_rating[sid] = True
        elif curr_rating >= 3.05:
            self._recovering_rating[sid] = False

        if is_monopoly:
            base_target = p_opt
        elif T <= 180:
            short_base = min(p_opt, max(int(round(0.53 * R)), min(p_opt, int(round(self._zone_avg_est[sid])))))
            ramp_win = max(6, int(0.20 * T))
            if ticks_left <= ramp_win:
                full_win = max(1, min(ramp_win - 1, int(0.08 * T)))
                s_frac = min(1.0, (ramp_win - ticks_left) / max(1, ramp_win - full_win))
                base_target = int(round(short_base + s_frac * (p_opt - short_base)))
            else:
                base_target = short_base
        else:
            progress_t = min(1.0, engine.tick / max(1, T))
            p_ramp = int(round(R * (0.50 + 0.075 * progress_t)))
            min_profitable = min(p_opt, max(math.ceil(unit_cost) + 9, p_ramp))

            if self._recovering_rating.get(sid, False):
                rec_floor = min(p_opt, max(math.ceil(unit_cost) + 7, int(round(0.47 * R))))
                non_end = max(rec_floor, min(p_opt, int(math.floor(self._zone_avg_est[sid] - 1))))
            elif curr_rating >= 4.65:
                alpha_r = min(1.0, (curr_rating - 4.65) / 0.33)
                harvest_p = int(round(self._zone_avg_est[sid] * (1.05 + 0.12 * alpha_r)))
                non_end = max(min_profitable, min(p_opt, harvest_p))
            else:
                undercut_p = int(math.floor(self._zone_avg_est[sid] - 1))
                non_end = min(p_opt, undercut_p) if undercut_p > min_profitable else min_profitable

            end_win = max(14, int(0.10 * T))
            if ticks_left <= end_win:
                full_win = max(1, min(end_win - 1, int(0.06 * T)))
                t_frac = min(1.0, (end_win - ticks_left) / max(1, end_win - full_win))
                base_target = int(round(non_end + t_frac * (p_opt - non_end)))
            else:
                base_target = non_end

        base_target = max(1, min(1_000_000, int(base_target)))

        # 1. Empty-store / critical-shortage shield (avoid frequent R spikes that crater rating).
        if available <= 0:
            chosen = r_ceil if engine.tick <= 3 else base_target
        elif available < _willing(engine, customers, base_target):
            p = base_target
            while p < r_ceil and _willing(engine, customers, p) > available:
                p += 1
            chosen = p
        else:
            chosen = base_target

        # 2. Zero-Overflow Price Clearance Guard: convert imminent shelf overflow into cash + rating.
        if engine.store_stock[sid] + inc_active > shelf_cap - 4:
            need_sell = engine.store_stock[sid] + inc_active - (shelf_cap - 10)
            floor_clear = min_sup + 2
            if need_sell > 0 and chosen > floor_clear:
                clear_p = floor_clear
                for p in range(chosen, floor_clear - 1, -1):
                    if _willing(engine, customers, p) >= need_sell:
                        clear_p = p
                        break
                chosen = min(chosen, clear_p)

        chosen = max(1, min(1_000_000, int(chosen)))
        return chosen, base_target

    def _offered_price(self, engine: Engine, supplier, reserved: list[int], tiers: list[int]) -> int:
        util = (engine.supplier_used_capacity[supplier.id] + reserved[supplier.id]) / max(
            1, supplier.capacity_per_tick
        )
        next_tier = next((p for p in tiers if p > supplier.price_per_unit), None)
        is_cheapest = supplier.price_per_unit <= engine._min_supplier_price
        if is_cheapest and util > 0.45:
            bump = 2 if util > 0.75 else 1
            if next_tier is None:
                return supplier.price_per_unit + bump
            return min(next_tier, supplier.price_per_unit + bump)
        premium = 1 if util > 0.85 else 0
        if next_tier is None:
            return supplier.price_per_unit + premium
        cap_tier = next_tier if next_tier == supplier.price_per_unit + 1 else next_tier - 1
        return min(supplier.price_per_unit + premium, cap_tier)

    def _update_stock_mult(self, engine: Engine, sid: int) -> None:
        """Self-correct the stock buffer: grow on observed shortages, decay on sustained surplus."""
        stock = engine.store_stock[sid]
        if sid not in self._prev_avail:
            return
        m = self._stock_mult.get(sid, 1.0)
        last_d = self._last_demand.get(sid, 0)
        shortage = stock <= 0 or (last_d > 0 and stock < 0.25 * last_d)

        if shortage:
            m = min(float(self.cfg["stock_mult_max"]), m * float(self.cfg["stock_mult_up"]))
            self._surplus_run[sid] = 0
        elif last_d > 0 and stock > 1.5 * last_d:
            self._surplus_run[sid] = self._surplus_run.get(sid, 0) + 1
            if self._surplus_run[sid] >= 3:
                m = max(1.0, m * 0.95)
        else:
            self._surplus_run[sid] = 0
        self._stock_mult[sid] = m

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
        # Suppliers where our own order sat QUEUED >=2 ticks are saturated (others fill the capacity): spill over.
        stuck = {c.supplier_id for c in live
                 if c.status == "QUEUED" and c.submitted_tick is not None and t >= c.submitted_tick + 2}
        d_limit = min(d_max, 35 if t < 100 else d_max)
        horizon = min(T, t + d_limit)
        penalty = engine.rules.contract_cancel_penalty_percent / 100.0
        tight_cash_or_end = (team.balance < 22_000 and t < 3) or ticks_left < 16
        d_min_opt = 2 if ticks_left < 16 else (10 if (not tight_cash_or_end and d_limit >= 10) else min(4, d_limit))
        d_min_split = min(4, d_limit) if (tight_cash_or_end or d_limit < 10) else 10

        needs: list[tuple[int, int, int, int, int]] = []
        for sid, base_target, customers_supply in store_targets:
            demand = _willing(engine, customers_supply, base_target)
            if demand <= 0:
                continue
            shelf = engine.map.stores[sid].shelf_capacity
            self._last_demand[sid] = demand
            mult = self._stock_mult.get(sid, 1.0)
            target_stock = min(int(0.80 * shelf), math.ceil(demand * float(self.cfg["buffer"]) * mult))

            scheduled: dict[int, int] = {}
            for c in live:
                if c.store_id != sid:
                    continue
                first = c.start_tick + 1 if c.status == "ACTIVE" and c.start_tick is not None else t + 2
                last = min(horizon, self._last_delivery(c, T))
                for k in range(max(first, t + 1), last + 1):
                    scheduled[k] = scheduled.get(k, 0) + c.quantity_per_tick

            incoming_next = scheduled.get(t + 1, 0)
            if engine.store_stock[sid] >= 0.55 * shelf and incoming_next >= 0.85 * demand:
                continue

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
            micro_thresh = max(5, int(0.08 * demand))
            if first_gap < micro_thresh and engine.store_stock[sid] + incoming_next >= demand:
                continue
            if first_gap <= 0:
                continue

            options: list[tuple[tuple[float, int], int, int]] = []
            for d in range(d_min_opt, d_limit + 1):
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
                    if self._bad_suppliers.get(s.id, -1) < t and s.id not in stuck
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
            if budget >= d_min_split * cost_per_tick:
                shared_d = min(d_limit, budget // cost_per_tick)
                scale = 1.0
            else:
                shared_d = d_min_split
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
                    util = (engine.supplier_used_capacity[s.id] + reserved[s.id]) / max(1, s.capacity_per_tick)
                    is_cheapest = s.price_per_unit <= engine._min_supplier_price
                    d_eff = min(d, 20) if (is_cheapest and util > 0.55) else min(d, 35 if t < 100 else d_max)
                    if d_eff < d_min_opt and not tight_cash_or_end:
                        d_eff = d_min_opt
                    if d_eff < 2:
                        continue
                    offered = self._offered_price(engine, s, reserved, tiers)
                    if offered * d_eff >= base_target * (d_eff - 1):
                        if s.price_per_unit * d_eff < base_target * (d_eff - 1):
                            offered = s.price_per_unit
                        else:
                            continue
                    candidates.append((s.id in stuck, offered, free_cap < remaining_qty, -free_cap, s.id, s, free_cap, d_eff))

                if not candidates:
                    break
                candidates.sort()
                _, offered, _, _, _, supplier, free_cap, d_eff = candidates[0]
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
            if (
                self.cfg["cycle"]
                and c.status == "ACTIVE"
                and c.duration_ticks >= 10
                and c.end_tick - 1 == t
                and c.end_tick <= T - 1
            ):
                engine.cancel_contract(self.team_id, c.id)

        live = [c for c in team.contracts.values() if c.status in ("QUEUED", "ACTIVE")]
        R = engine._reservation_price
        store_targets: list[tuple[int, int, list[int]]] = []
        demand_by_sid: dict[int, int] = {}

        for sid in sorted(team.owned_stores):
            customers = _customers_for_rating(engine, sid)
            curr_rating = engine.store_rating[sid]
            self._update_stock_mult(engine, sid)
            eff_rating = min(3.0, curr_rating * 1.25) if curr_rating < 2.0 else curr_rating
            customers_supply = customers if eff_rating == curr_rating else _customers_for_rating(
                engine, sid, rating_override=eff_rating
            )

            store_live = [c for c in live if c.store_id == sid]
            if store_live:
                total_q = sum(c.quantity_per_tick for c in store_live)
                unit_cost = sum(c.offered_price * c.quantity_per_tick for c in store_live) / max(1, total_q)
            else:
                unit_cost = float(engine._min_supplier_price)

            active_delivering = [
                c for c in store_live
                if c.status == "ACTIVE" and c.start_tick is not None and c.start_tick < t + 1 <= self._last_delivery(c, T)
            ]
            arriving = sum(c.quantity_per_tick for c in active_delivering)
            inc_active = sum(
                c.quantity_per_tick
                for c in store_live
                if c.status == "ACTIVE" and c.start_tick is not None and c.start_tick < t + 1 <= c.end_tick
            )
            available = engine.store_stock[sid] + arriving
            chosen, base_target = self._choose_price(
                engine, sid, customers, unit_cost, available, inc_active=inc_active
            )

            if chosen != engine.store_price[sid]:
                engine.set_price(self.team_id, sid, int(chosen))

            self._prev_avail[sid] = int(available)
            self._prev_rating[sid] = curr_rating
            self._prev_price[sid] = int(chosen)
            self._prev_shielded[sid] = chosen >= R
            demand_by_sid[sid] = _willing(engine, customers, base_target)
            store_targets.append((sid, base_target, customers_supply))

        # Only cancel QUEUED contracts stuck >= 4 ticks when the store actually lacks stock for demand.
        cancelled_any = False
        for c in list(live):
            if (
                c.id < 10**12
                and c.status == "QUEUED"
                and t >= c.submitted_tick + 4
                and engine.store_stock[c.store_id] < demand_by_sid.get(c.store_id, 0)
            ):
                if engine.cancel_contract(self.team_id, c.id) is not None:
                    self._bad_suppliers[c.supplier_id] = t + 2
                    cancelled_any = True

        if cancelled_any:
            live = [c for c in team.contracts.values() if c.status in ("QUEUED", "ACTIVE")]

        reserved = [0] * len(engine.map.suppliers)
        for c in live:
            if c.status == "QUEUED":
                reserved[c.supplier_id] += c.quantity_per_tick

        self._decide_supply(engine, store_targets, live, reserved)
