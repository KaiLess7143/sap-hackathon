"""Derive paired top-seven statistics from the existing per-game benchmark."""
import csv
import math
import random
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent
TOP7 = ["PPO40", "PPO_storefirst100", "discrete_expert", "multi_supplier",
        "adaptive", "heuristic_H4", "heuristic_H7"]


def load():
    with (ROOT / "games.csv").open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    rows = [r for r in load() if r["candidate"] in TOP7]
    groups = defaultdict(dict)
    for r in rows:
        groups[int(r["seed"])][r["candidate"]] = r
    seeds = sorted(groups)
    summary = []
    for bot in TOP7:
        values = [float(groups[s][bot]["net_worth"]) for s in seeds]
        ranks = [int(groups[s][bot]["rank"]) for s in seeds]
        diffs = [values[i] - float(groups[s]["PPO40"]["net_worth"])
                 for i, s in enumerate(seeds)]
        mean = sum(values) / len(values)
        sd = math.sqrt(sum((x-mean)**2 for x in values)/(len(values)-1))
        dmean = sum(diffs)/len(diffs)
        dsd = math.sqrt(sum((x-dmean)**2 for x in diffs)/(len(diffs)-1)) if bot != "PPO40" else 0
        se = dsd / math.sqrt(len(diffs)) if bot != "PPO40" else 0
        qualified = sum(r[bot]["qualified"].lower() == "true" for r in groups.values())
        summary.append({"bot": bot, "games": len(values), "mean_net_worth": mean,
                        "std_net_worth": sd, "mean_rank": sum(ranks)/len(ranks),
                        "qualified": qualified, "mean_stores": sum(int(groups[s][bot]["team_store_count"]) for s in seeds)/len(seeds),
                        "paired_diff_vs_PPO40": dmean, "paired_95ci_low": dmean-1.96*se,
                        "paired_95ci_high": dmean+1.96*se,
                        "paired_wins_vs_PPO40": sum(d>0 for d in diffs)})
    with (ROOT / "top7_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w=csv.DictWriter(f, fieldnames=list(summary[0])); w.writeheader(); w.writerows(summary)
    with (ROOT / "top7_games.csv").open("w", newline="", encoding="utf-8") as f:
        fields=list(rows[0]); w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
    # Same-seed raw-worth matchup matrix. Rows are wins across 50 games.
    with (ROOT / "top7_pairwise.csv").open("w", newline="", encoding="utf-8") as f:
        w=csv.writer(f); w.writerow(["bot"]+TOP7)
        for a in TOP7:
            w.writerow([a]+[sum(float(groups[s][a]["net_worth"]) > float(groups[s][b]["net_worth"]) for s in seeds) for b in TOP7])
    for x in summary:
        print(x)
    print(f"seeds={len(seeds)}, top-seven games={len(rows)}")


if __name__ == "__main__": main()
