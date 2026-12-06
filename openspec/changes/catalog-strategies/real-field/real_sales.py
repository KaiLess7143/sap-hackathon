"""Every store sale of every real game we have a live log of -> real_sales.csv, and the maps -> real_maps.json.

    python real_sales.py [LOGDIR ...]      # default: all of runs/live

One row per sold round: the store's value (customers per tick), its rank in that map (0 = best,
1 = worst), the price, and how many teams ever led the round (a lower bound on the bidders).
Two logs of the same game give one set of rows."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
FIELDS = ["game", "round", "store", "value", "rank", "price", "leaders", "winner"]


def state_of(log: Path):
    for line in open(log / "http.jsonl"):
        h = json.loads(line)
        if h["path"] == "/game/state" and h["status"] == 200:
            state = h["reply"] if isinstance(h["reply"], dict) else json.loads(h["reply"])
            if state.get("zones") and state.get("stores"):
                return state


def snapshot_of(log: Path):
    """The map of the log's game, in the format of simulator.map_loader.load_runtime_map."""
    state, shelves, suppliers = state_of(log), {}, []
    if not state:
        return None
    for line in open(log / "http.jsonl"):
        h = json.loads(line)
        reply = json.loads(h["reply"]) if isinstance(h.get("reply"), str) and h["reply"][:1] in "[{" else h.get("reply")
        if h["status"] != 200 or h["method"] != "GET" or not reply:
            continue
        if h["path"] == "/suppliers" and not suppliers:
            suppliers = [{k: x[k] for k in ("id", "name", "pricePerUnit", "capacityPerTick")} for x in reply]
        elif h["path"].startswith("/stores/"):
            shelves[reply["id"]] = reply["shelfCapacity"]
    if not suppliers or len(shelves) < len(state["stores"]):
        return None
    return {"state": {"zones": [{k: z[k] for k in ("id", "name", "population", "storeIds")} for z in state["zones"]],
                      "stores": [{"id": s["id"], "name": s["name"]} for s in state["stores"]]},
            "stores": [{"id": s["id"], "shelfCapacity": shelves[s["id"]]} for s in state["stores"]],
            "suppliers": suppliers}


def sales(log: Path):
    state = state_of(log)
    if not state:
        return []
    value: dict = {}
    for z in state["zones"]:
        for s in z["storeIds"]:
            value[s] = value.get(s, 0) + z["population"] / len(z["storeIds"])
    ids = {s["name"]: s["id"] for s in state["stores"]}
    ordered = sorted(value.values(), reverse=True)
    last, leaders = {}, {}
    for line in open(log / "events.jsonl"):
        e = json.loads(line)
        if e.get("event") != "auction":
            continue
        a = e["parsed"]
        last[a["roundId"]] = a
        if a.get("currentLeader"):
            leaders.setdefault(a["roundId"], set()).add(a["currentLeader"])
    rows = []
    for rid, a in sorted(last.items()):
        store = ids.get(a["storeName"])
        if a["status"] == "OPEN" or not a.get("currentLeader") or store not in value:
            continue
        rows.append({"game": None, "round": rid, "store": a["storeName"], "value": round(value[store], 1),
                     "rank": round(ordered.index(value[store]) / max(1, len(ordered) - 1), 3),
                     "price": a["currentHighBid"], "leaders": len(leaders[rid]), "winner": a["currentLeader"]})
    return rows


def main() -> None:
    logs = [Path(p) for p in sys.argv[1:]] or sorted((HERE.parents[3] / "runs" / "live").iterdir())
    games: list[dict] = []  # one {round: row} per game
    maps: list[dict] = []
    for log in logs:
        if not (log / "events.jsonl").exists():
            continue
        found = {r["round"]: r for r in sales(log)}
        if not found:
            continue
        snapshot = snapshot_of(log)
        if snapshot and snapshot["state"] not in [m["state"] for m in maps]:
            maps.append(snapshot)
        for game in games:
            shared = set(game) & set(found)
            if shared and all(game[r]["store"] == found[r]["store"] for r in shared):
                game.update(found)
                break
        else:
            games.append(found)
    with open(HERE / "real_sales.csv", "w", newline="") as out:
        writer = csv.DictWriter(out, FIELDS)
        writer.writeheader()
        for number, game in enumerate(games, 1):
            for rid in sorted(game):
                writer.writerow(dict(game[rid], game=number))
    (HERE / "real_maps.json").write_text(json.dumps(maps))
    print(f"{len(maps)} different maps")
    for number, game in enumerate(games, 1):
        print(f"game {number}: {len(game)} sales")


if __name__ == "__main__":
    main()
