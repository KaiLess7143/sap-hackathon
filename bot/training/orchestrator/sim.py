"""Sim harness on Colab: sweep (seed memory) and paired eval.

  PYTHONPATH=.:openspec/changes/catalog-strategies/real-field python -m bot.training.orchestrator.sim sweep --out seed.json
  ... sim eval --memory seed.json --ticks 500,250 --games 40
Experts and orchestrator play with open bidding (as play_live --no-snipe) on the real map vs calibrated or style fields."""
from __future__ import annotations

import argparse
import json
import os
import random
import statistics as st
import sys
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RF = ROOT / "openspec/changes/catalog-strategies/real-field"
sys.path[:0] = [str(RF), str(ROOT)]
from bot.training.simulator.rival_styles import STYLES  # noqa: E402,I001  (first: avoids a circular import)
import calibrated  # noqa: E402
from real_bidders import play  # noqa: E402
from bot.training.orchestrator import features as F, memory as M, pool as P  # noqa: E402
from bot.training.orchestrator.bot import OrchestratorBot  # noqa: E402
from bot.training.simulator.engine import Engine  # noqa: E402
from bot.training.simulator.map_loader import load_runtime_map  # noqa: E402
from bot.training.simulator.rules import GameRules  # noqa: E402

MAP = json.loads((RF / "map.json").read_text())
STYLE_FIELD = ["climber", "winner", "queue_jumper_t500", "bargain_hunter_t500", "adaptive_snipe_t500", "sniper", "two_store",
               "secure_first", "value_aggr", "champion", "playbot_smart", "playbot_naive"]
STYLE_FIELD = [s for s in STYLE_FIELD if s in STYLES]
FIELDS = ("calibrated", "styles")
_RECORDS = {}


def _records(path):
    if path not in _RECORDS:
        _RECORDS[path] = M.load(path)["records"] if path else []
    return _RECORDS[path]


def game(job):
    who, seed, T, n, field, mem = job
    rng = random.Random(f"{field}-{seed}-{T}-{n}")
    me = rng.randrange(n)
    engine = Engine(load_runtime_map(MAP), list(range(n)), starting_balance=100_000, playing_ticks=T,
                    rng=random.Random(rng.getrandbits(32)), rules=GameRules(auction_round_duration_ms=10_000))
    if field == "calibrated":
        market, rivals = calibrated.Market(seed), [i for i in range(n) if i != me]
        bots = [None if i == me else (calibrated.STRONG if i % 2 else calibrated.WEAKER)(i, market, rivals) for i in range(n)]
    else:
        bots = [None if i == me else STYLES[rng.choice(STYLE_FIELD)](i) for i in range(n)]
        for b in bots:
            if b is not None and hasattr(b, "cfg"):
                b.cfg.update(timing="open", jump_when_securing=False)
    feats = F.game_features(engine)
    if who == "orchestrator":
        bot = OrchestratorBot(me, mode="final", records=_records(mem))
        bot.configure_open_bidding(True)
    else:
        bot = STYLES[who](me)
        bot.cfg.update(timing="open", jump_when_securing=False)
    bots[me] = bot
    play(engine, bots)
    worth = [engine.net_worth(i) for i in range(n)]
    rank = 1 + sum(w > worth[me] for w in worth)
    return {"who": who, "plan": getattr(bot, "chosen", who), "seed": seed, "T": T, "teams": n, "field": field, "rank": rank,
            "net": worth[me], "qualified": bool(engine.teams[me].owned_stores) and engine.classification(me) is None,
            "features": feats, "fallback": getattr(bot, "fallback_reason", None)}


def safe_game(job):
    import signal

    def boom(*_):
        raise TimeoutError
    signal.signal(signal.SIGALRM, boom)
    signal.alarm(90)
    try:
        return game(job)
    except Exception as exc:  # noqa: BLE001 - a hung or failing game is dropped, not fatal
        print("DROPPED", job, repr(exc)[:200], flush=True)
        return None
    finally:
        signal.alarm(0)


def run(jobs, workers):
    out = []
    with Pool(workers) as p:
        for i, r in enumerate(p.imap(safe_game, jobs, chunksize=1)):
            out.append(r)
            if i % 25 == 0:
                print(f"{i}/{len(jobs)}", flush=True)
    return [r for r in out if r]


def cmd_sweep(a):
    experts = a.experts.split(",")
    jobs = [(e, 1000 + s, T, n, f, None) for e in experts for T in (250, 500) for n in (14, 20) for f in FIELDS
            for s in range(a.games)]
    rows = run(jobs, a.workers)
    json.dump(rows, open(a.out + ".raw", "w"))
    recs = [M.make_record("sim", r["features"], r["who"], r["rank"], r["teams"], r["net"], r["qualified"],
                          game_id=f"{r['field']}-{r['seed']}-{r['T']}-{r['teams']}", field={"field": r["field"]}) for r in rows]
    M.atomic_write(a.out, {"version": 1, "records": recs})
    for T in (250, 500):
        print(f"T={T}")
        for e in experts:
            rs = [r for r in rows if r["who"] == e and r["T"] == T]
            print(f"  {e:16} score {st.mean(M.make_record('s',{},e,r['rank'],r['teams'],0,r['qualified'])['score'] for r in rs):.3f} "
                  f"rank {st.mean(r['rank'] for r in rs):5.2f} dnq {1 - sum(r['qualified'] for r in rs) / len(rs):.2f} "
                  f"net {st.mean(r['net'] for r in rs):10,.0f}")
    print("overall score:", sorted(((round(st.mean(M.make_record('s', {}, e, r['rank'], r['teams'], 0, r['qualified'])['score'] for r in rows if r['who'] == e), 3), e) for e in experts), reverse=True))


def cmd_eval(a):
    who = a.experts.split(",") + ["orchestrator"]
    jobs = [(w, 50_000 + s, T, a.teams, f, a.memory) for T in map(int, a.ticks.split(",")) for w in who
            for f in FIELDS for s in range(a.games // len(FIELDS))]
    rows = run(jobs, a.workers)
    json.dump(rows, open(a.out, "w"))
    for T in map(int, a.ticks.split(",")):
        print(f"T={T} teams={a.teams} games/arm={a.games}")
        for w in who:
            rs = [r for r in rows if r["who"] == w and r["T"] == T]
            print(f"  {w:16} rank {st.mean(r['rank'] for r in rs):5.2f} dnq {1 - sum(r['qualified'] for r in rs) / len(rs):.2f} "
                  f"net {st.mean(r['net'] for r in rs):10,.0f}" + (f" picks {sorted(set(r['plan'] for r in rs))}" if w == "orchestrator" else ""))


def cmd_ingest(a):
    """Finished live games in runs/live/*/summary.md -> records (plan = the bot's rule name)."""
    import re
    recs = []
    for d in sorted(Path(a.live).glob("2026*")):
        try:
            txt = (d / "summary.md").read_text()
            if "outcome: finished" not in txt:
                continue
            bot = re.search(r"bot: rule:(\w+)", txt).group(1)
            rank, teams = map(int, re.search(r"rank: (\d+) of (\d+)", txt).groups())
            score = int(re.search(r"final score: (\d+)", txt).group(1))
            T = int(re.search(r'"playing_ticks": (\d+)', (d / "events.jsonl").read_text()).group(1))
            board = json.loads(re.search(r"```\n(\[.*?\])\n```", txt, re.S).group(1))
            engine = Engine(load_runtime_map(MAP), list(range(teams)), starting_balance=100_000, playing_ticks=T)
            recs.append(M.make_record("live", F.game_features(engine), bot, rank, teams, score, True,
                                      [r["teamName"] for r in board], game_id=d.name))
        except Exception as exc:  # noqa: BLE001
            print("skip", d.name, repr(exc))
    d = M.load(a.memory) if Path(a.memory).exists() else {"version": 1, "records": []}
    d["records"] += recs
    M.atomic_write(a.memory, d)
    print(f"ingested {len(recs)} live records -> {a.memory}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sweep"); s.add_argument("--out", required=True); s.add_argument("--games", type=int, default=5)
    s.add_argument("--experts", default=",".join(P.CANDIDATES)); s.add_argument("--workers", type=int, default=os.cpu_count())
    e = sub.add_parser("eval"); e.add_argument("--memory", required=True); e.add_argument("--ticks", default="500,250")
    e.add_argument("--games", type=int, default=40); e.add_argument("--teams", type=int, default=20)
    e.add_argument("--experts", default=",".join(P.POOL)); e.add_argument("--out", default="eval.json")
    e.add_argument("--workers", type=int, default=os.cpu_count())
    i = sub.add_parser("ingest"); i.add_argument("--live", default="runs/live"); i.add_argument("--memory", required=True)
    a = ap.parse_args()
    {"sweep": cmd_sweep, "eval": cmd_eval, "ingest": cmd_ingest}[a.cmd](a)
