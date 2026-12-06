"""Focus-vs-random-field eval: python -m bot.training.counter_eval --focus a,b,c --games 60 --out F.jsonl [--ticks 500] [--workers 2]

Each game: the focus bots take random seats, the rest are filled with random styles from ALL of STYLES.
Same seed -> same seats and field for every focus set (paired). Prints avg rank / DNQ rate / mean net worth.
"""
from __future__ import annotations
import argparse, json, random, statistics, sys, time
from multiprocessing import Pool
from .simulator.rival_styles import STYLES
from .tournament.common import Game, breakdown, TEAMS



N_TEAMS = TEAMS


def register(spec: str) -> str:
    """'counter@shade=0.6+margin=0.1' -> a STYLES entry with CFG overrides ('+' separates, values: number/true/false/text)."""
    base, _, kv = spec.partition("@")
    if kv:
        over = {}
        for item in kv.split("+"):
            k, _, v = item.partition("=")
            try:
                over[k] = {"true": True, "false": False}[v] if v in ("true", "false") else float(v) if "." in v or "e" in v else int(v)
            except ValueError:
                over[k] = v
        STYLES[spec] = lambda tid, b=STYLES[base], o=over: b(tid, **o)
    return spec


def play(args):
    focus, seed, ticks, pool = args
    rng = random.Random(seed * 7919 + 13)
    seats = rng.sample(range(N_TEAMS), len(focus))
    specs = [f"raw:{rng.choice(pool)}" for _ in range(N_TEAMS)]
    for s, f in zip(seats, focus):
        specs[s] = f"raw:{f}"
    e = Game(seed, specs, playing_ticks=ticks).run()
    rows = {b["team"]: b for b in breakdown(e)}
    return [dict(seed=seed, bot=f, seat=s, rank=rows[s]["rank"], nw=rows[s]["net_worth"],
                 qualified=rows[s]["qualified"], stores=rows[s]["stores"]) for s, f in zip(seats, focus)]


def summarize(rows):
    by = {}
    for r in rows:
        by.setdefault(r["bot"], []).append(r)
    out = [f"{'bot':22} n  avg_rank  dnq%   mean_nw   median_nw"]
    for b, rs in sorted(by.items(), key=lambda kv: statistics.fmean(r["rank"] for r in kv[1])):
        out.append(f"{b:22} {len(rs):3d} {statistics.fmean(r['rank'] for r in rs):7.2f} "
                   f"{100*sum(not r['qualified'] for r in rs)/len(rs):5.1f} "
                   f"{statistics.fmean(r['nw'] for r in rs):10.0f} {statistics.median(r['nw'] for r in rs):10.0f}  {statistics.fmean(r['stores'] for r in rs):.2f}")
    return "\n".join(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--focus", required=True)
    p.add_argument("--games", type=int, default=60)
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--ticks", type=int, default=500)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--out", required=True)
    p.add_argument("--pool", default="", help="comma list of background styles (default all STYLES)")
    p.add_argument("--teams", type=int, default=20)
    a = p.parse_args()
    focus = [register(f) for f in a.focus.split(",")]
    pool = [register(x) for x in a.pool.split(",")] if a.pool else sorted(s for s in STYLES if "@" not in s)
    N_TEAMS = a.teams
    jobs = [(focus, s, a.ticks, pool) for s in range(a.start, a.start + a.games)]
    rows, t0 = [], time.time()
    with Pool(a.workers) as P, open(a.out, "a") as f:
        for i, r in enumerate(P.imap_unordered(play, jobs)):
            rows += r
            for x in r:
                f.write(json.dumps(x) + "\n")
            f.flush()
            print(f"game {i+1}/{len(jobs)} {time.time()-t0:.0f}s", file=sys.stderr, flush=True)
    print(summarize(rows))
