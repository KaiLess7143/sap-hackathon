"""What happened in a live game, from our own logs: our teams and everyone else.

    python analyze_game.py LOGDIR [LOGDIR ...] [--ours "Echipa 13,Echipa 14"] [--out report.md]

Public data only (server events): leaderboard, auction results, and each store's rating and owner.
Rivals' prices, stock and contracts are not visible and are not guessed."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def read(folders: list[str]):
    ticks, rounds, zones, ratings, mine = {}, {}, {}, {}, {}
    for folder in folders:
        tick = 0
        for line in open(Path(folder) / "events.jsonl"):
            event = json.loads(line)
            if event.get("kind") != "event" or not event.get("parsed"):
                continue
            name, data = event["event"], event["parsed"]
            if name == "tick":
                tick = data["tick"] if data.get("phase") != "AUCTION" else 0
                if data.get("phase") != "AUCTION":
                    ticks[tick] = {r["teamName"]: r for r in data["leaderboard"]}
            elif name == "auction":
                rounds[data["roundId"]] = data  # the last state of a round is its result
            elif name == "zone-stats":
                for z in data["zones"]:
                    zones[z["zoneId"]] = (z["population"], [s["storeId"] for s in z["stores"]])
                    for s in z["stores"]:
                        if s.get("ownerTeam"):
                            ratings.setdefault(tick, {})[s["storeId"]] = (s["ownerTeam"], s["rating"], s["storeName"])
            elif name == "market":
                for s in data["stores"]:
                    mine.setdefault(s["storeId"], []).append((tick, s["rating"], s["usedShelfSpace"], s["shelfCapacity"]))
    return ticks, rounds, zones, ratings, mine


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folders", nargs="+")
    parser.add_argument("--ours", default="Echipa 13,Echipa 14")
    parser.add_argument("--out")
    args = parser.parse_args()
    ticks, rounds, zones, ratings, mine = read(args.folders)
    ours = args.ours.split(",")

    value, names = {}, {}
    for population, stores in zones.values():
        for s in stores:
            value[s] = value.get(s, 0) + population / len(stores)
    owned: dict[str, set] = {}
    for at in ratings.values():
        for sid, (team, _, name) in at.items():
            owned.setdefault(team, set()).add(sid)
            names[name] = sid
    paid, order = {}, {}
    for number, rid in enumerate(sorted(rounds), 1):
        r = rounds[rid]
        sid = names.get(r.get("storeName"))
        if sid is not None and r.get("currentLeader"):
            paid[sid], order[sid] = r.get("currentHighBid"), number

    out = []
    if not ticks:
        out.append("No playing ticks in these logs yet.")
        out.append(f"Auction rounds seen: {len(rounds)}.")
        for rid in sorted(rounds):
            r = rounds[rid]
            if r.get("currentLeader"):
                sid = names.get(r["storeName"])
                out.append(f"- {r['storeName']}: {r['currentLeader']} {r['currentHighBid']:,}"
                           + (f" (value {value[sid]:.0f})" if sid is not None else ""))
    else:
        last = max(ticks)
        board = sorted(ticks[last].values(), key=lambda r: -r["score"])
        marks = [t for t in (int(last * f) for f in (0.2, 0.5, 0.8)) if t in ticks]
        out += [f"# Game at tick {last}: {len(board)} teams", "",
                "| # | team | score | revenue | rev/tick (last 50) | stores: value, paid (round) | mean rating "
                + " / ".join(f"t{m}" for m in marks) + f" / t{last} |",
                "|---|---|---|---|---|---|---|"]
        before = ticks.get(max((t for t in ticks if t <= last - 50), default=min(ticks)))
        span = last - max((t for t in ticks if t <= last - 50), default=min(ticks))
        for place, row in enumerate(board, 1):
            team = row["teamName"]
            stores = sorted(owned.get(team, ()), key=lambda s: -value.get(s, 0))
            detail = "; ".join(f"{s}: {value.get(s, 0):.0f}, "
                               + (f"{paid[s]:,} (r{order[s]})" if s in paid else "?") for s in stores) or "none"
            marks_rating = []
            for m in marks + [last]:
                at = ratings.get(max((t for t in ratings if t <= m), default=-1), {})
                mean = [r for t, r, _ in at.values() if t == team]
                marks_rating.append(f"{sum(mean) / len(mean):.2f}" if mean else "-")
            speed = (row["totalRevenue"] - before[team]["totalRevenue"]) / span if span and before and team in before else 0
            label = f"**{team}**" if team in ours else team
            out.append(f"| {place if place <= 99 else '-'} | {label} | {row['score']:,} | {row['totalRevenue']:,} "
                       f"| {speed:,.0f} | {detail} | {' / '.join(marks_rating)} |")
        out += ["", "## Our stores (stock on the shelf)"]
        for sid, rows in sorted(mine.items()):
            playing = [r for r in rows if r[0] > 20]
            if playing:
                low = sum(r[2] < 0.05 * r[3] for r in playing) / len(playing)
                out.append(f"- store {sid} (value {value.get(sid, 0):.0f}): rating {playing[0][1]:.2f} -> {playing[-1][1]:.2f}, "
                           f"shelf nearly empty {low:.0%} of the time")
    report = "\n".join(out) + "\n"
    if args.out:
        Path(args.out).write_text(report)
    print(report)


if __name__ == "__main__":
    main()
