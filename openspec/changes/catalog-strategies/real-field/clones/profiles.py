"""What every team of a recorded game did, as numbers -> profiles.json + a table.

    python -I profiles.py FOLDER [OUT.json]      # default: profiles.json"""
from __future__ import annotations

import json
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from gamedump import Dump, replay  # noqa: E402

BUCKETS = (0, 10, 30, 60, 120, 250, 400, 480, 501)  # playing ticks


def bucket(t):
    return max(i for i, low in enumerate(BUCKETS[:-1]) if t >= low)


def med(values, default=None):
    return round(st.median(values), 3) if values else default


def extract(folder):
    dump = Dump(folder)
    engine = dump.engine()
    R = engine._reservation_price
    value = {i: sum(engine.map.zones[z].population / len(engine.map.zones[z].store_ids) for z in s.zone_ids)
             for i, s in enumerate(engine.map.stores)}
    ordered = sorted(value.values(), reverse=True)
    rank = {s: ordered.index(v) / (len(ordered) - 1) for s, v in value.items()}
    base = {i: s.price_per_unit for i, s in enumerate(engine.map.suppliers)}

    rounds = {int(r["ID"]): r for r in dump.table("auction_rounds")}
    bids: dict[int, dict[int, list]] = {}  # team -> round -> [(seconds before end, amount)]
    from datetime import datetime
    stamp = datetime.fromisoformat
    for r in dump.table("auction_bids"):
        rid = int(r["ROUND_ID"])
        left = (stamp(rounds[rid]["END_TIME"]) - stamp(r["TIMESTAMP"])).total_seconds()
        bids.setdefault(dump.team_index[int(r["TEAM_ID"])], {}).setdefault(rid, []).append((left, int(r["AMOUNT"])))

    # per store and tick: price, rating before the tick, units sold and demanded
    names = {n: i for i, n in enumerate(dump.team_names)}
    import csv
    rows = list(csv.DictReader(open(Path(folder) / "stores_by_tick.csv", newline="")))
    by_store: dict[int, dict[int, dict]] = {}
    for r in rows:
        by_store.setdefault(dump.store_index[int(r["store_id"])], {})[int(r["tick"])] = r

    contracts = dump.table("contracts")
    out = {}
    for team, name in enumerate(dump.team_names):
        won = []
        sealed = []
        for rid, round_ in rounds.items():
            store = dump.store_index[int(round_["STORE_ID"])]
            if round_["WINNER_TEAM_ID"] and dump.team_index[int(round_["WINNER_TEAM_ID"])] == team:
                won.append((rid, rank[store], int(round_["WINNING_BID"])))
        won.sort()
        mine = bids.get(team, {})
        auction = []
        for rid, round_ in sorted(rounds.items()):
            if sum(w[0] < rid for w in won) >= 2:
                break  # no free slot any more
            store = dump.store_index[int(round_["STORE_ID"])]
            made = mine.get(rid, [])
            final = int(round_["WINNING_BID"] or 0)
            top = max((a for _, a in made), default=0)
            auction.append({"rank": round(rank[store], 3), "round": rid - min(rounds), "owned": sum(w[0] < rid for w in won),
                            "top": top, "won": any(w[0] == rid for w in won), "final": final,
                            "first_left": round(max((l for l, _ in made), default=0), 2),
                            "last_left": round(min((l for l, _ in made), default=0), 2), "bids": len(made)})
        stores = [dump.store_index[int(r["STORE_ID"])] for r in rounds.values()
                  if r["WINNER_TEAM_ID"] and dump.team_index[int(r["WINNER_TEAM_ID"])] == team]
        price = {}  # "bucket,high rating" -> [price / R]
        served, ticks_seen, cover = 0, 0, []
        for store in stores:
            for t, r in by_store.get(store, {}).items():
                p, sold, demanded = int(r["price"] or 0), int(r["sold"] or 0), int(r["demanded"] or 0)
                if t < 1 or p <= 0:
                    continue
                high = float(r["rating"] or 3) >= 4.5
                price.setdefault(f"{bucket(t)},{int(high)}", []).append(p / R)
                if demanded > 0:
                    ticks_seen += 1
                    served += sold >= 0.8 * demanded
                    cover.append((int(r["stock_after_tick"] or 0) + sold) / demanded)
        own = [c for c in contracts if dump.team_index[int(c["TEAM_ID"])] == team]
        out[name] = {
            "net_worth": int(dump.results[team]["FINAL_SCORE"]), "revenue": int(dump.results[team]["TOTAL_REVENUE"]),
            "stores": [{"rank": round(r, 3), "price": p} for _, r, p in won],
            "auction": auction,
            "price": {k: med(v) for k, v in price.items()},
            "price_all": med([x for v in price.values() for x in v], 40 / R),
            "served_share": round(served / max(1, ticks_seen), 3),
            "cover": med(cover, 1.0),  # units available over units wanted, median tick
            "duration": med([int(c["DURATION_TICKS"]) for c in own], 5),
            "premium": med([int(c["OFFERED_PRICE"]) - base[dump.supplier_index[int(c["SUPPLIER_ID"])]] for c in own], 0),
            "contracts": len(own),
            "cancel_share": round(sum(c["STATUS"] == "CANCELLED" for c in own) / max(1, len(own)), 3),
            "supplier_price": med([base[dump.supplier_index[int(c["SUPPLIER_ID"])]] for c in own], min(base.values())),
        }
    return dump, out, R


if __name__ == "__main__":
    dump, profiles, R = extract(sys.argv[1])
    (Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "profiles.json").write_text(json.dumps({"R": R, "map": dump.snapshot, "ticks": dump.ticks, "teams": profiles}))
    print(f"reservation price {R:.1f}")
    print(f"{'team':14} {'net':>9} {'stores (rank:price)':28} {'p0-10':>6} {'p10-60':>6} {'p60-250':>7} {'p400+':>6} {'served':>6} {'cover':>5} {'dur':>4} {'prem':>4} {'cancel':>6} {'bid_left':>8}")
    for name, p in sorted(profiles.items(), key=lambda x: -x[1]["net_worth"]):
        def at(*buckets):
            values = [v for k, v in p["price"].items() if int(k.split(",")[0]) in buckets]
            return st.mean(values) * R if values else 0
        lefts = [a["last_left"] for a in p["auction"] if a["bids"]]
        stores = " ".join(f"{s['rank']:.2f}:{s['price'] // 1000}k" if s["price"] >= 1000 else f"{s['rank']:.2f}:{s['price']}" for s in p["stores"])
        print(f"{name:14} {p['net_worth'] // 1000:8}k {stores:28} {at(0):6.0f} {at(1, 2):6.0f} {at(3, 4):7.0f} {at(6, 7):6.0f} {p['served_share']:6.0%} {p['cover']:5.2f} {p['duration']:4.0f} {p['premium']:4.0f} {p['cancel_share']:6.0%} {med(lefts, 0):7.1f}s")
