"""Decision trees and forests learned from what the best teams did in real games.

    python -I tree.py DUMP [DUMP ...]      (folders from ~/Downloads, read as data only)

Examples: one per tick and owned store of the 6 best teams of each game. Inputs are only things a bot can
also see while playing. Outputs: the price (share of the reservation price) and the stock on hand plus
arriving (in ticks of demand). The depth is chosen by learning on one game and measuring on the other.
Writes results/tree.json (the forests used by simulator/tree_bot.py)."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FEATURES = ("progress", "ticks_left", "rating", "stock_cover", "demand_shelf", "value", "rivals", "own_stores")
TARGETS = ("price", "cover")
TOP, TREES = 6, 60


def rows(path: Path):
    with open(path, newline="") as handle:
        return list(csv.DictReader(handle))


def examples(folder: Path):
    db = folder / "db"
    suppliers = rows(db / "suppliers.csv")
    R = 3 * np.mean([float(s["PRICE_PER_UNIT"]) for s in suppliers])
    best = sorted(rows(db / "team_results.csv"), key=lambda r: -float(r["FINAL_SCORE"]))[:TOP]
    teams = {r["TEAM_NAME"] for r in best}
    population = {z["ID"]: float(z["POPULATION"]) for z in rows(db / "zones.csv")}
    zones: dict[str, list[str]] = {}
    members: dict[str, list[str]] = {}
    for r in rows(db / "zone_stores.csv"):
        zones.setdefault(r["STORE_ID"], []).append(r["ZONE_ID"])
        members.setdefault(r["ZONE_ID"], []).append(r["STORE_ID"])
    value = {s: sum(population[z] / len(members[z]) for z in zs) for s, zs in zones.items()}
    top_value = max(value.values())
    arriving: dict[tuple[str, int], float] = {}
    for c in rows(db / "contracts.csv"):
        if not c["START_TICK"]:
            continue
        end = int(c["END_TICK"])
        if c["CANCELLED_TICK"]:
            end = min(end, int(c["CANCELLED_TICK"]) - 1)
        for t in range(int(c["START_TICK"]), end + 1):
            arriving[c["STORE_ID"], t] = arriving.get((c["STORE_ID"], t), 0.0) + float(c["QUANTITY_PER_TICK"])
    ticks: dict[int, dict[str, dict]] = {}
    for r in rows(folder / "stores_by_tick.csv"):
        ticks.setdefault(int(r["tick"]), {})[r["store_id"]] = r
    total = max(ticks)
    X, Y = [], []
    for t in sorted(ticks):
        if t - 1 not in ticks or t >= total:
            continue
        now, before = ticks[t], ticks[t - 1]
        owners = [r["owner"] for r in now.values() if r["owner"]]
        for sid, r in now.items():
            if r["owner"] not in teams or sid not in zones:
                continue
            last = before[sid]
            demand = float(last["demanded"] or 0)
            if demand <= 0 or not (last["rating"] and last["stock_after_tick"] and r["price"]):
                continue  # parts of the dump have no rating or stock
            stock = float(last["stock_after_tick"] or 0)
            rivals = {s for z in zones[sid] for s in members[z]
                      if s != sid and now[s]["owner"] and now[s]["owner"] != r["owner"]}
            X.append((t / total, min(100, total - t), float(last["rating"]), min(6.0, stock / demand),
                      demand / float(r["shelf"]), value[sid] / top_value, len(rivals), owners.count(r["owner"])))
            # at R and above nobody buys, however high the number
            Y.append((min(1.0, float(r["price"]) / R), min(5.0, (stock + arriving.get((sid, t), 0.0)) / demand)))
    return np.array(X), np.array(Y), sorted(teams)


def grow(X, y, depth, leaf, rng, tries):
    """A regression tree as nested lists: [value] or [feature, threshold, low, high]."""
    if depth == 0 or len(y) < 2 * leaf or y.std() < 1e-9:
        return [float(np.median(y))]
    best = None
    for f in rng.choice(X.shape[1], tries, replace=False):
        order = np.argsort(X[:, f], kind="stable")
        x, ys = X[order, f], y[order]
        total, squares = np.cumsum(ys), np.cumsum(ys * ys)
        n = np.arange(1, len(ys))
        error = (squares[:-1] - total[:-1] ** 2 / n
                 + squares[-1] - squares[:-1] - (total[-1] - total[:-1]) ** 2 / (len(ys) - n))
        valid = (n >= leaf) & (n <= len(ys) - leaf) & (x[1:] > x[:-1])
        if valid.any():
            i = np.flatnonzero(valid)[np.argmin(error[valid])]
            if best is None or error[i] < best[0]:
                best = (error[i], int(f), float((x[i] + x[i + 1]) / 2))
    if best is None:
        return [float(np.median(y))]
    _, f, cut = best
    low = X[:, f] <= cut
    return [f, cut, grow(X[low], y[low], depth - 1, leaf, rng, tries),
            grow(X[~low], y[~low], depth - 1, leaf, rng, tries)]


def predict_one(tree, x):
    while len(tree) > 1:
        tree = tree[2] if x[tree[0]] <= tree[1] else tree[3]
    return tree[0]


def forest(X, y, depth, leaf, count, seed=1):
    rng = np.random.default_rng(seed)
    trees = []
    for _ in range(count):
        pick = rng.integers(0, len(y), len(y)) if count > 1 else np.arange(len(y))
        trees.append(grow(X[pick], y[pick], depth, leaf, rng, 5 if count > 1 else X.shape[1]))
    return trees


def predict(trees, X):
    return np.array([np.mean([predict_one(t, x) for t in trees]) for x in X])


def main():
    sys.setrecursionlimit(10_000)
    folders = [Path(p).expanduser() for p in sys.argv[1:]]
    data = [examples(f) for f in folders]
    for f, (X, _, teams) in zip(folders, data):
        print(f"{f.name}: {len(X)} examples from {', '.join(teams)}")
    saved = {"features": FEATURES}
    for column, target in enumerate(TARGETS):
        print(f"\n{target}: mean absolute error on the game NOT learned from")
        folds = [(a, b) for a in range(len(data)) for b in range(len(data)) if a != b]
        flat = np.mean([np.abs(data[b][1][:, column] - np.median(data[a][1][:, column])).mean() for a, b in folds])
        print(f"  one number for everything          {flat:.4f}")
        results = []
        for depth, leaf, count in ((2, 200, 1), (4, 100, 1), (8, 30, 1), (14, 5, 1), (24, 2, 1),
                                   (4, 100, TREES), (8, 30, TREES), (14, 5, TREES), (24, 2, TREES)):
            seen, unseen = [], []
            for a, b in folds:
                trees = forest(data[a][0], data[a][1][:, column], depth, leaf, count)
                seen.append(np.abs(predict(trees, data[a][0][::4]) - data[a][1][::4, column]).mean())
                unseen.append(np.abs(predict(trees, data[b][0][::4]) - data[b][1][::4, column]).mean())
            results.append((float(np.mean(unseen)), depth, leaf, count))
            print(f"  depth {depth:2} trees {count:2}: same game {np.mean(seen):.4f}  other game {np.mean(unseen):.4f}",
                  flush=True)
        error, depth, leaf, count = min(results)
        X = np.concatenate([d[0] for d in data])
        y = np.concatenate([d[1][:, column] for d in data])
        saved[target] = forest(X, y, depth, leaf, count)
        used = np.zeros(len(FEATURES))

        def walk(node, level):
            if len(node) > 1:
                used[node[0]] += 2.0 ** -level
                walk(node[2], level + 1)
                walk(node[3], level + 1)

        for tree in saved[target]:
            walk(tree, 0)
        print(f"  chosen: depth {depth}, {count} trees (error {error:.4f}); what it looks at: "
              + ", ".join(f"{FEATURES[i]} {used[i] / used.sum():.0%}" for i in np.argsort(-used)[:4]))
    (HERE / "results" / "tree.json").write_text(json.dumps(saved, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
