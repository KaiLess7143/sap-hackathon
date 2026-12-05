"""Renders a journal batch from game records (bot/training/game_records.py).

python -m runs.journal.render --games games/<run id> --out runs/journal/batch-001 --batch 1 [--prev DIR]

Writes boxplot.png, networth.png, map.png and section.md into --out.
Reads only the JSON records. Headless (Agg).
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

BATCH_SIZE = 20


def load(path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(path).rglob("*.json"))]


def seats(games):
    """Yield (game, team, bot, final-row) for every seat."""
    for g in games:
        for row in g["final"]:
            yield g, row["team"], g["bots"][row["team"]], row


def leaderboard(games) -> list[dict]:
    by = defaultdict(list)
    for _, _, bot, row in seats(games):
        by[bot].append(row)
    out = []
    for bot, rows in by.items():
        nw = [r["net_worth"] for r in rows]
        out.append({"bot": bot, "seats": len(rows), "mean": statistics.fmean(nw), "median": statistics.median(nw),
                    "rank": statistics.fmean(r["rank"] for r in rows),
                    "wins": sum(r["rank"] == 1 for r in rows),
                    "with_store": sum(r["stores"] > 0 for r in rows)})
    return sorted(out, key=lambda r: -r["mean"])


def profile(games) -> list[dict]:
    acc = defaultdict(lambda: defaultdict(list))
    sup_units = defaultdict(lambda: defaultdict(int))
    for g, team, bot, row in seats(games):
        m, a = g["map"], acc[bot]
        owned = [s for s, o in enumerate(g["owner"]) if o == team]
        if owned:
            a["cap"].append(statistics.fmean(m["stores"][s]["capacity"] for s in owned))
        a["stores"].append(len(owned))
        bids = [b for r in g["auction"] for b in r["bids"] if b[0] == team]
        bid_rounds = {i for i, r in enumerate(g["auction"]) if any(b[0] == team for b in r["bids"])}
        won = [r for r in g["auction"] if r["winner"] == team]
        a["bids"].append(len(bids))
        a["bid_rounds"].append(len(bid_rounds))
        a["won"].append(len(won))
        a["bid_sizes"].extend(b[1] for b in bids)
        a["win_price"].extend(r["price"] for r in won)
        prices = [p for s in owned if s < len(g["price"]) for p in g["price"][s] if p > 0]
        if prices:
            a["price_ratio"].append(statistics.fmean(prices) / m["avg_wholesale"])
        cons = [c for c in g["contracts"] if c[1] == team]
        a["contracts"].append(len(cons))
        a["cancelled"].append(sum(c[9] >= 0 for c in cons))
        a["duration"].extend(c[6] for c in cons)
        for c in cons:
            sup_units[bot][m["suppliers"][c[3]]["name"]] += c[4] * c[6]
    out = []
    mean = lambda xs: statistics.fmean(xs) if xs else math.nan  # noqa: E731
    for bot, a in acc.items():
        tot = sum(sup_units[bot].values())
        mix = ", ".join(f"{n} {100 * u / tot:.0f}%" for n, u in
                        sorted(sup_units[bot].items(), key=lambda kv: -kv[1])[:3]) if tot else "-"
        nbid = sum(a["bid_rounds"])
        out.append({"bot": bot, "stores": mean(a["stores"]), "capacity": mean(a["cap"]),
                    "bids": mean(a["bids"]), "bid_size": mean(a["bid_sizes"]),
                    "win_rate": sum(a["won"]) / nbid if nbid else math.nan,
                    "win_price": mean(a["win_price"]), "price_ratio": mean(a["price_ratio"]),
                    "mix": mix, "contracts": mean(a["contracts"]),
                    "cancel": sum(a["cancelled"]) / max(1, sum(a["contracts"])),
                    "duration": mean(a["duration"])})
    return out


def colors(bots):
    cmap = plt.get_cmap("tab20")
    return {b: cmap(i % 20) for i, b in enumerate(sorted(bots))}


def table_md(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] +
                     ["| " + " | ".join(r) + " |" for r in rows])


def f0(x):
    return "-" if x != x else f"{x:,.0f}"


def f1(x, d=2):
    return "-" if x != x else f"{x:.{d}f}"


def fig_box(games, order, col, path):
    data = defaultdict(list)
    for _, _, bot, row in seats(games):
        data[bot].append(row["net_worth"])
    fig, ax = plt.subplots(figsize=(max(6, 0.7 * len(order) + 2), 4.5))
    bp = ax.boxplot([data[b] for b in order], patch_artist=True, showfliers=True, flierprops={"markersize": 3})
    for patch, b in zip(bp["boxes"], order):
        patch.set_facecolor(col[b])
    ax.set_xticks(range(1, len(order) + 1), [b.replace("rule:", "") for b in order], rotation=40, ha="right")
    ax.set_ylabel("final net worth")
    ax.set_title("Net worth per bot (all seats)")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def fig_ticks(games, order, col, path):
    series = defaultdict(list)
    for g, team, bot, _ in seats(games):
        if bot in order:
            series[bot].append(g["net_worth"][team])
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for bot in order:
        runs = series[bot]
        n = min(len(r) for r in runs)
        ax.plot(range(1, n + 1), [statistics.fmean(r[i] for r in runs) for i in range(n)],
                color=col[bot], label=bot.replace("rule:", ""), lw=2)
    ax.set_xlabel("tick")
    ax.set_ylabel("mean net worth")
    ax.set_title("Net worth over ticks, top bots")
    ax.grid(alpha=0.3)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def representative(games, board):
    """Game whose finishing order of bots is closest to the batch-wide mean ranks."""
    mean_rank = {r["bot"]: r["rank"] for r in board}
    return min(games, key=lambda g: sum(abs(r["rank"] - mean_rank[g["bots"][r["team"]]]) for r in g["final"]))


def layout(m):
    """No coordinates in the map data: zones on a circle, stores around their zone(s)."""
    nz = len(m["zones"])
    centre = {z["id"]: (3 * math.cos(2 * math.pi * i / nz), 3 * math.sin(2 * math.pi * i / nz))
              for i, z in enumerate(m["zones"])}
    pos = {}
    for z in m["zones"]:
        own = [s for s in z["stores"] if len(m["stores"][s]["zones"]) == 1]
        for k, s in enumerate(own):
            a = 2 * math.pi * k / max(1, len(own)) + 0.5
            pos[s] = (centre[z["id"]][0] + 0.75 * math.cos(a), centre[z["id"]][1] + 0.75 * math.sin(a))
    for s in m["stores"]:
        if s["id"] not in pos:
            zs = [centre[z] for z in s["zones"]]
            pos[s["id"]] = (statistics.fmean(p[0] for p in zs), statistics.fmean(p[1] for p in zs))
    return centre, pos


def fig_map(g, col, path):
    m = g["map"]
    centre, pos = layout(m)
    fig, ax = plt.subplots(figsize=(7.5, 7.5))
    for z in m["zones"]:
        cx, cy = centre[z["id"]]
        ax.add_patch(plt.Circle((cx, cy), 1.15, color="#e8e8e8", zorder=0))
        ax.text(cx, cy + 1.25, f"{z['name']} ({z['population']})", ha="center", fontsize=8, color="#555")
    won = {r["store"]: r for r in g["auction"]}
    for s in m["stores"]:
        x, y = pos[s["id"]]
        owner = g["owner"][s["id"]]
        c = col[g["bots"][owner]] if owner >= 0 else "white"
        ax.scatter([x], [y], s=s["capacity"] / 2, color=c, edgecolors="#333", linewidths=0.8, zorder=3)
        r = won.get(s["id"])
        ax.text(x, y - 0.22, f"t{owner} {r['price']}" if owner >= 0 and r else "-", ha="center", fontsize=6)
    used = sorted({g["bots"][o] for o in g["owner"] if o >= 0})
    ax.legend([plt.Line2D([], [], marker="o", ls="", color=col[b]) for b in used],
              [b.replace("rule:", "") for b in used], fontsize=7, frameon=False, loc="upper left",
              bbox_to_anchor=(1.0, 1.0))
    ax.set_title(f"Store owners at game end (seed {g['seed']}, {g.get('lobby') or ''}); label = team, price paid")
    ax.set_aspect("equal")
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def analysis(board, prev_board):
    lines = []
    top = board[0]
    gap = f", {100 * (top['mean'] / board[1]['mean'] - 1):.0f}% above {board[1]['bot']}" \
        if len(board) > 1 and board[1]["mean"] > 0 else ""
    lines.append(f"{top['bot']} leads with mean net worth {top['mean']:,.0f} and {top['wins']} wins in "
                 f"{top['seats']} seats{gap}.")
    worst = board[-1]
    lines.append(f"{worst['bot']} is last (mean {worst['mean']:,.0f}, mean rank {worst['rank']:.1f}); "
                 f"{sum(r['with_store'] < r['seats'] for r in board)} bots had seats that ended with no store.")
    if prev_board:
        pm = {r["bot"]: r["mean"] for r in prev_board}
        d = [(r["mean"] - pm[r["bot"]], r["bot"]) for r in board if r["bot"] in pm]
        if d:
            big = max(d, key=lambda x: abs(x[0]))
            lines.append(f"Biggest change vs the previous batch: {big[1]} {big[0]:+,.0f} mean net worth.")
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--games", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--batch", type=int, required=True)
    ap.add_argument("--prev", default=None, help="games dir of the previous batch")
    a = ap.parse_args(argv)
    games = load(a.games)
    if not games:
        ap.error(f"no game records under {a.games}")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    board = leaderboard(games)
    prev_board = leaderboard(load(a.prev)) if a.prev and Path(a.prev).exists() and load(a.prev) else None
    order = [r["bot"] for r in board]
    col = colors(order)
    fig_box(games, order, col, out / "boxplot.png")
    fig_ticks(games, order[:5], col, out / "networth.png")
    rep = representative(games, board)
    fig_map(rep, col, out / "map.png")

    first = (a.batch - 1) * BATCH_SIZE + 1
    rel = f"journal/{out.name}"
    lb = table_md(["bot", "seats", "mean net worth", "median", "mean rank", "wins", "seats with a store"],
                  [[r["bot"], str(r["seats"]), f0(r["mean"]), f0(r["median"]), f1(r["rank"], 1),
                    str(r["wins"]), str(r["with_store"])] for r in board])
    pf = table_md(["bot", "stores", "store capacity", "bids/game", "mean bid", "auction win rate",
                   "mean win price", "price / wholesale", "supplier mix", "contracts/game", "cancelled",
                   "mean duration"],
                  [[p["bot"], f1(p["stores"], 1), f0(p["capacity"]), f1(p["bids"], 1), f0(p["bid_size"]),
                    f1(p["win_rate"]), f0(p["win_price"]), f1(p["price_ratio"]), p["mix"],
                    f1(p["contracts"], 1), f"{100 * p['cancel']:.0f}%", f1(p["duration"], 1)]
                   for p in sorted(profile(games), key=lambda p: order.index(p["bot"]))])
    md = [f"## Batch {a.batch} (games {first}-{first + len(games) - 1})", "",
          "### Leaderboard", "", lb, "",
          f"![net worth per bot]({rel}/boxplot.png)", "",
          f"![net worth over ticks]({rel}/networth.png)", "",
          f"### Map (seed {rep['seed']}, {rep.get('lobby') or ''})", "",
          f"![store owners]({rel}/map.png)", "",
          "### Strategy profile", "", pf, "",
          "Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean "
          "posted price over owned stores and ticks divided by the mean supplier price.", "",
          "### Analysis", "", *analysis(board, prev_board), ""]
    (out / "section.md").write_text("\n".join(md), encoding="utf-8")
    print(f"batch {a.batch}: {len(games)} games -> {out}")


if __name__ == "__main__":
    main()
