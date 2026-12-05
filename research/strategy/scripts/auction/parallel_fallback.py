"""Q6: closing resolution / FALLBACK exploits.

Part A - batch schedule for ZONE_PARALLEL on the default map (deterministic:
         GameService.calculateBatches walks zones by id; known in LOBBY).
Part B - scripted demo in the validated simulator (auction.py is a port of
         AuctionService): one rival leads 3 rounds of a batch, our early floor
         bids (1, 2, ...) win the round(s) the rival can no longer take.
Part C - SEQUENTIAL proof-by-simulation: FALLBACK never occurs (random bidders,
         10k auctions).
Part D - Monte-Carlo in ZONE_PARALLEL: value of "floor bids at batch open on
         every round" on top of our normal last-second snipe, against rivals
         who bid on several rounds of a batch at once (no cash/slot
         reservation across open rounds).

Run: PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref" python parallel_fallback.py
"""
from __future__ import annotations

import random

from common import GAME_MAP, START_CASH, Engine, RULES
from bot.training.simulator.auction import zone_batches
from bot.training.simulator.rules import GameRules
from seq_auction_mc import Econ

PAR_RULES = GameRules(auction_strategy="ZONE_PARALLEL")


def part_a():
    print("## A. ZONE_PARALLEL batches (default map, deterministic order)")
    for i, b in enumerate(zone_batches(GAME_MAP)):
        names = []
        for s in b:
            st = GAME_MAP.stores[s]
            zs = "+".join(GAME_MAP.zones[z].name for z in st.zone_ids)
            names.append(f"{st.name} [{zs}]")
        print(f"- batch {i}: " + "; ".join(names))


def part_b():
    print("\n## B. Scripted FALLBACK demo (simulator port of AuctionService.closeRound)")
    eng = Engine(GAME_MAP, [0, 1, 2], starting_balance=START_CASH, playing_ticks=50, rules=PAR_RULES)
    rounds = sorted(eng.open_rounds, key=lambda r: r.id)
    names = [GAME_MAP.stores[r.store_id].name for r in rounds]
    # t=0..: we (team 0) place floor bids 1 on every round of the batch (500 ms apart: cooldown)
    t = 0
    for r in rounds:
        eng.now_ms = t
        ok = eng.submit_bid(0, r.id, 1)
        t += 500
    # rival A (team 1, 100k, 0 stores) leads three rounds; cash is not reserved
    # across open rounds, so the sum of its leading bids (60k+45k+35k) exceeds its cash
    for r, amt in zip(rounds[:3], (60000, 45000, 35000)):
        eng.now_ms = t
        eng.submit_bid(1, r.id, amt)
        t += 500
    # rival B (team 2, 0 stores) only bids on the 4th round, 20k
    eng.now_ms = t
    eng.submit_bid(2, rounds[3].id, 20000)
    t += 500
    eng.advance_auction(10_250 - 0)
    for r, n in zip(rounds, names):
        print(f"- {n}: bids={[(b.team_id, b.amount) for b in r.bids]} -> winner={r.winner} outcome={r.win_outcome}")
    print(f"  balances: us={eng.teams[0].balance}, A={eng.teams[1].balance}, B={eng.teams[2].balance}")
    # second demo: the slot cap instead of cash
    eng = Engine(GAME_MAP, [0, 1], starting_balance=START_CASH, playing_ticks=50, rules=PAR_RULES)
    rounds = sorted(eng.open_rounds, key=lambda r: r.id)
    t = 0
    for r in rounds[:3]:
        eng.now_ms = t; eng.submit_bid(0, r.id, 1); t += 500
    for r, amt in zip(rounds[:3], (30000, 25000, 20000)):
        eng.now_ms = t; eng.submit_bid(1, r.id, amt); t += 500
    eng.advance_auction(10_250)
    print("  cap variant (A leads 3 rounds with 30k/25k/20k, holds 100k):")
    for r in rounds[:3]:
        print(f"  - {GAME_MAP.stores[r.store_id].name}: winner={r.winner} outcome={r.win_outcome}")


def part_c(n_auctions=3000):
    print("\n## C. SEQUENTIAL: does FALLBACK ever happen? (random bidders, random amounts)")
    rng = random.Random(5)
    outcomes = {}
    for _ in range(n_auctions // 100):
        eng = Engine(GAME_MAP, list(range(6)), starting_balance=START_CASH, playing_ticks=50, rules=RULES, rng=rng)
        while eng.phase == "AUCTION":
            r = eng.open_rounds[0]
            for _k in range(rng.randint(0, 8)):
                tid = rng.randrange(6)
                hi = r.high_bid.amount if r.high_bid else 0
                eng.now_ms += 501
                if eng.now_ms >= r.ends_at_ms:
                    break
                eng.submit_bid(tid, r.id, min(eng.teams[tid].balance, hi + rng.randint(1, 30000)) or 1)
            eng.advance_auction(max(0, r.ends_at_ms - eng.now_ms + 250))
            o = eng.last_auction_result["win_outcome"]
            outcomes[o] = outcomes.get(o, 0) + 1
    print(f"outcomes over {sum(outcomes.values())} rounds: {outcomes}")


# ------------------------------------------------------------------ part D
def store_pop(x):
    return sum(GAME_MAP.zones[z].population for z in GAME_MAP.stores[x].zone_ids)


def run_parallel(teams, econ, rng, floor: str, us_cap_frac=0.5):
    """teams: list of dicts {tid, kind, f, cash, owned, stuck, fb}. floor in
    {"none", "all", "if0", "best"}: where we place floor bids at batch open.
    Returns owner list; teams[0]["fb"] counts our FALLBACK wins."""
    owner = [-1] * len(GAME_MAP.stores)
    for batch in zone_batches(GAME_MAP):
        bids = {s: [] for s in batch}  # list of (amount, ts, tid)
        ts = 0

        def high(s):
            return max(bids[s], key=lambda b: (b[0], -b[1]), default=(0, 0, None))

        us = teams[0]
        best = max(batch, key=store_pop)
        # 1) floor bids at open (us). Cooldown 500 ms x 4 rounds = 2 s << 10 s round.
        if len(us["owned"]) < 2:
            targets = {"none": [], "all": batch, "if0": batch if not us["owned"] else [],
                       "best": [best]}[floor]
            for s in targets:
                h = high(s)[0]
                if h + 1 <= us["cash"]:
                    ts += 1
                    bids[s].append((h + 1, ts, 0))
        # 2) naive bots: one bid on the first round they see, then never again
        for t in teams[1:]:
            if t["kind"] == "NAIVE" and not t["stuck"]:
                s = batch[0]
                amt = max(int(t["f"] * t["cash"]), high(s)[0] + 1)
                if amt <= t["cash"]:
                    ts += 1
                    bids[s].append((amt, ts, t["tid"]))
                    t["stuck"] = True
        # 3) multi-round greedy bots: English up to f*cash on EVERY round of the batch
        #    (cash is not reserved across open rounds; slot check only at bid time)
        for s in batch:
            caps = [(int(t["f"] * t["cash"]), t["tid"]) for t in teams[1:]
                    if t["kind"] == "MULTI" and len(t["owned"]) < 2 and int(t["f"] * t["cash"]) > high(s)[0]]
            caps.sort(reverse=True)
            base = high(s)[0]
            # every losing bidder's last bid ~ its cap; the top one bids second+1
            for c, tid in caps[1:][::-1]:
                ts += 1
                bids[s].append((c, ts, tid))
            if caps:
                c, tid = caps[0]
                ts += 1
                bids[s].append((min(c, max(base, caps[1][0] if len(caps) > 1 else 0) + 1), ts, tid))
        # single-target bots: sealed f*cash on the most populous store of the batch
        for t in teams[1:]:
            if t["kind"] == "SINGLE" and len(t["owned"]) < 2:
                c = int(t["f"] * t["cash"])
                if c > high(best)[0]:
                    ts += 1
                    bids[best].append((c, ts, t["tid"]))
        # 4) our last-second snipe on the best-value store (h+1 if within cap)
        if len(us["owned"]) < 2:
            cap = int(us_cap_frac * us["cash"])
            h = high(best)
            if h[2] != 0 and h[0] + 1 <= cap:
                ts += 1
                bids[best].append((h[0] + 1, ts, 0))
        # 5) close: rounds by descending high bid (ties: earlier timestamp) -
        #    AuctionService.openNextRound (parallel branch) + closeRound
        order = sorted(batch, key=lambda s: (-high(s)[0], high(s)[1]))
        for s in order:
            ranked = sorted(bids[s], key=lambda b: (-b[0], b[1]))
            for i, (amt, _, tid) in enumerate(ranked):
                t = teams[tid]
                if len(t["owned"]) >= 2 or t["cash"] < amt:
                    continue
                t["cash"] -= amt
                t["owned"].append(s)
                owner[s] = tid
                if i > 0:
                    t["fb"] += 1
                break
    return owner


def part_d(runs=2000):
    print("\n## D. ZONE_PARALLEL MC: floor bids at batch open (T=50)")
    print("floor = none | all (every round of every batch) | if0 (all rounds, only while we own 0 stores) | best (only the most populous store of each batch)")
    econ = Econ(50)
    print("| N | rival mix | floor | E[our stores] | E[spent] | E[NW] | P(DNQ) | E[our FALLBACK wins] | E[rank] |")
    print("|---|---|---|---|---|---|---|---|---|")
    for n in (4, 8, 16):
        for mix in ("multi", "mixed", "naive+single"):
            for floor in ("none", "all", "if0", "best"):
                rng = random.Random(n * 10 + ("multi", "mixed", "naive+single").index(mix))
                acc = {"st": 0, "sp": 0, "nw": 0, "dnq": 0, "fb": 0, "rk": 0}
                for _ in range(runs):
                    teams = [{"tid": 0, "kind": "US", "f": 0.5, "cash": START_CASH, "owned": [], "stuck": False, "fb": 0}]
                    for i in range(1, n):
                        kinds = {"multi": ["MULTI"], "mixed": ["MULTI", "NAIVE", "SINGLE"], "naive+single": ["NAIVE", "SINGLE"]}[mix]
                        kind = rng.choice(kinds)
                        teams.append({"tid": i, "kind": kind, "f": rng.uniform(0.2, 0.8), "cash": START_CASH,
                                      "owned": [], "stuck": False, "fb": 0})
                    owner = run_parallel(teams, econ, rng, floor)
                    cash = {t["tid"]: t["cash"] for t in teams}
                    nw = econ.team_values(owner, cash, {t["tid"]: (0.01 if t["kind"] == "NAIVE" else 1.0) for t in teams})
                    us = teams[0]
                    ranked = sorted(teams, key=lambda t: (0 if t["owned"] else 1, -nw[t["tid"]]))
                    acc["rk"] += 1 + ranked.index(us)
                    acc["st"] += len(us["owned"])
                    acc["sp"] += START_CASH - us["cash"]
                    acc["nw"] += nw[0]
                    acc["dnq"] += 0 if us["owned"] else 1
                    acc["fb"] += us["fb"]
                print(f"| {n} | {mix} | {floor} | {acc['st']/runs:.2f} | {acc['sp']/runs:,.0f} | "
                      f"{acc['nw']/runs:,.0f} | {acc['dnq']/runs:.3f} | {acc['fb']/runs:.2f} | {acc['rk']/runs:.2f} |")


if __name__ == "__main__":
    part_a()
    part_b()
    part_c()
    part_d()
