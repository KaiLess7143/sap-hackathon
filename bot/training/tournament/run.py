"""Paired expert tournament in 20-team lobbies.

python3 -m bot.training.tournament.run --participants rule:strong,rule:adaptive --lobby mixed \
    --seeds 0:50 --out DIR --workers 8

Seat layout: 20 seats form G=5 seat groups of 4 (group g = seats 4g to 4g+3). In every game each
participant takes one seat; participant i uses slot j=(i+seed) mod 20, which sits in group j mod G,
position j // G. Over G=5 consecutive seeds every participant therefore occupies every seat group. Remaining seats come from the lobby preset:
  rule_heavy   rule-bot roster only
  expert_heavy extra copies of the participants (role "background")
  mixed        alternating roster / participant copies
Statistics use only the focus seats (one per participant per game).
"""
from __future__ import annotations

import argparse
import csv
import math
import statistics
import time
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

from .. import game_records
from .common import BACKGROUND_STYLES, TEAMS, Game, breakdown, filter_specs

LOBBIES = ("rule_heavy", "expert_heavy", "mixed")
GROUPS = 5


def seat_for(slot: int) -> int:
    return (slot % GROUPS) * (TEAMS // GROUPS) + slot // GROUPS


def layout(participants: list[str], lobby: str, seed: int) -> list[tuple[str, str]]:
    """20 (spec, role) pairs; role is 'focus' for the participants under test."""
    p = len(participants)
    if p > TEAMS:
        raise ValueError("at most 20 participants")
    seats: list = [None] * TEAMS
    for i, spec in enumerate(participants):
        seats[seat_for((i + seed) % TEAMS)] = (spec, "focus")
    roster = [f"rule:{s}" for s in BACKGROUND_STYLES]
    k = 0
    for s in range(TEAMS):
        if seats[s] is not None:
            continue
        use_rule = lobby == "rule_heavy" or (lobby == "mixed" and k % 2 == 0)
        pool = roster if use_rule else participants
        seats[s] = (pool[(seed + k) % len(pool)], "background")
        k += 1
    return seats


def play_one(args) -> list[dict]:
    participants, lobby, seed, ticks, *rest = args
    records = rest[0] if rest else None
    seats = layout(participants, lobby, seed)
    game = Game(seed, [s for s, _ in seats], playing_ticks=ticks)
    game.recorder = game_records.make(records, f"{seed}-{lobby}", game.specs, seed, lobby)
    e = game.run()
    rows = []
    for b in breakdown(e):
        spec, role = seats[b["team"]]
        rows.append({"lobby": lobby, "seed": seed, "seat": b["team"], "group": b["team"] // (TEAMS // GROUPS),
                     "participant": spec, "role": role, **{k: v for k, v in b.items() if k != "team"}})
    return rows


def t_crit(n: int) -> float:
    """Two-sided 95% critical value (Cornish-Fisher approximation of the t quantile)."""
    z, df = 1.959964, max(1, n - 1)
    return z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)


def mean_sd(xs):
    return (statistics.fmean(xs), statistics.stdev(xs) if len(xs) > 1 else 0.0) if xs else (math.nan, math.nan)


def summarize(rows: list[dict], participants: list[str], reference: str) -> list[dict]:
    out = []
    focus = [r for r in rows if r["role"] == "focus"]
    for lobby in sorted({r["lobby"] for r in focus}):
        by = defaultdict(dict)  # participant -> seed -> row
        for r in focus:
            if r["lobby"] == lobby:
                by[r["participant"]][r["seed"]] = r
        for p in participants:
            rs = list(by[p].values())
            if not rs:
                continue
            m, sd = mean_sd([r["net_worth"] for r in rs])
            diffs = [r["net_worth"] - by[reference][s]["net_worth"] for s, r in by[p].items() if s in by[reference]]
            dm, dsd = mean_sd(diffs)
            half = t_crit(len(diffs)) * dsd / math.sqrt(len(diffs)) if len(diffs) > 1 else math.nan
            out.append({"lobby": lobby, "participant": p, "games": len(rs), "mean": round(m), "sd": round(sd),
                        "diff_vs_ref": round(dm), "diff_ci_low": round(dm - half) if half == half else "",
                        "diff_ci_high": round(dm + half) if half == half else "",
                        "qualification_rate": round(statistics.fmean(r["qualified"] for r in rs), 3),
                        "mean_rank": round(statistics.fmean(r["rank"] for r in rs), 2),
                        "mean_stores": round(statistics.fmean(r["stores"] for r in rs), 2)})
    return out


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def report(summary: list[dict], rows: list[dict], reference: str, seconds: float, games: int) -> str:
    lines = ["# Expert tournament", "", f"Games: {games} ({games / seconds:.2f} games/s). Reference: `{reference}`. "
             "Interval: paired by seed vs the reference, 95%, t approximation. Rank: qualified teams first, then net worth "
             "(1 = best of 20).", ""]
    cols = ["participant", "games", "mean", "sd", "diff_vs_ref", "diff_ci_low", "diff_ci_high",
            "qualification_rate", "mean_rank", "mean_stores"]
    for lobby in sorted({s["lobby"] for s in summary}):
        lines += [f"## {lobby}", "", "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        for s in summary:
            if s["lobby"] == lobby:
                lines.append("| " + " | ".join(str(s[c]) for c in cols) + " |")
        lines.append("")
    focus = [r for r in rows if r["role"] == "focus"]
    lines += ["## Seat-group coverage (focus seats per participant and group)", ""]
    groups = sorted({r["group"] for r in focus})
    lines += ["| participant | " + " | ".join(f"group {g}" for g in groups) + " |", "|---|" + "---|" * len(groups)]
    for p in sorted({r["participant"] for r in focus}):
        lines.append(f"| {p} | " + " | ".join(str(sum(r["participant"] == p and r["group"] == g for r in focus))
                                                for g in groups) + " |")
    return "\n".join(lines) + "\n"


def parse_seeds(text: str) -> range:
    a, _, b = text.partition(":")
    return range(int(a), int(b)) if b else range(int(a), int(a) + 1)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--participants", required=True)
    ap.add_argument("--lobby", default=",".join(LOBBIES), help="comma list of " + "/".join(LOBBIES))
    ap.add_argument("--seeds", default="0:50", help="START:STOP (stop excluded)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--reference", default=None, help="participant spec (default: first)")
    ap.add_argument("--ticks", type=int, default=200)
    ap.add_argument("--records", default=None, help="dir for per-game JSON records (off by default)")
    a = ap.parse_args(argv)
    participants = filter_specs(a.participants.split(","))
    if not participants:
        ap.error("no usable participants")
    lobbies = a.lobby.split(",")
    if not set(lobbies) <= set(LOBBIES):
        ap.error(f"unknown lobby in {lobbies}")
    reference = a.reference or participants[0]
    if reference not in participants:
        ap.error(f"reference {reference} is not a usable participant")
    tasks = [(participants, lob, s, a.ticks, a.records) for lob in lobbies for s in parse_seeds(a.seeds)]
    t0 = time.time()
    if a.workers > 1:
        with Pool(a.workers) as pool:
            results = pool.map(play_one, tasks, chunksize=1)
    else:
        results = [play_one(t) for t in tasks]
    seconds = time.time() - t0
    rows = [r for g in results for r in g]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    summary = summarize(rows, participants, reference)
    write_csv(out / "games.csv", rows)
    write_csv(out / "summary.csv", summary)
    (out / "report.md").write_text(report(summary, rows, reference, seconds, len(tasks)))
    print(f"{len(tasks)} games in {seconds:.1f}s ({len(tasks) / seconds:.2f} games/s) -> {out}")


if __name__ == "__main__":
    main()
