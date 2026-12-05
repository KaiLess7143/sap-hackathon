"""Where does a BC expert lose money? Paired play-check variants that hand one head group back to the teacher.

    python -m bot.training.experts.diagnose --expert two_store --ckpt bc.pt --games 20 --workers 2 --out DIR
        [--groups store_bid,price_markup,contract,all_teacher,none,teacher,fastpoll] [--ticks 200]

Games are the play-check games: eval_seeds(expert, games), tournament lobby "mixed" with participants
[rule:<expert>, expert:<ckpt>]. In every variant each seat that holds the BC expert (focus seat and background copies)
is replaced by a HybridBot; the teacher seats stay as they are. `none` (variant bc_only) must reproduce the play-check
BC number when --ticks and the auction cadence match it (200 ticks, fixed 1000 ms step).

Variants: bc_only (none), teacher_store_bid, teacher_price_markup, teacher_contract (contract head incl. cancel, plus
supplier/quantity/duration), teacher_all, teacher (pure InterfaceBot teacher in the BC seats), bc_only_fastpoll (bc_only
with the datagen auction cadence: 1000 ms, 250 ms in the last second; the tournament Game polls every 1000 ms).
The markup head is a contract parameter: the teacher's markup is used only where the teacher signs, else the expert's.

The teacher runs shadowed in every HybridBot: its decisions are captured (interface.capture_playing / the raw
decide_auction), never applied. Its internal state assumes its own actions were applied, which is exact only for teacher_all.
Output: DIR/diagnose.json (variants, per-head on-policy agreement) and a printed table. Exits 0 even if a variant fails.
"""
from __future__ import annotations

import argparse
import json
import statistics
import time
import traceback
from multiprocessing import Pool
from pathlib import Path

from .. import interface
from ..interface import BID_PASS, CONTRACT_SIGN, HEADS, MAX_SLOTS
from ..simulator.engine import AUCTION
from ..simulator.rival_styles import STYLES

# Head groups; together they cover every interface.HEADS key exactly once.
GROUPS = {"store_bid": ("store", "bid"),
          "price_markup": ("price", "markup"),
          "contract": ("contract", "supplier", "quantity", "duration")}
CONTRACT_PARAMS = ("supplier", "markup", "quantity", "duration")  # meaningful only when contract == SIGN
ORDINAL_HEADS = ("price", "markup", "quantity", "duration")

# group name on the CLI -> (variant name, teacher heads, datagen cadence)
VARIANTS = {"none": ("bc_only", (), False),
            "store_bid": ("teacher_store_bid", GROUPS["store_bid"], False),
            "price_markup": ("teacher_price_markup", GROUPS["price_markup"], False),
            "contract": ("teacher_contract", GROUPS["contract"], False),
            "all_teacher": ("teacher_all", tuple(HEADS), False),
            "teacher": ("teacher", None, False),  # None: plain InterfaceBot teacher, no expert
            "fastpoll": ("bc_only_fastpoll", (), True)}
REFERENCE_VARIANT = "bc_only"


# ----------------------------------------------------------------------------------------- pure helpers
def combine_playing(teacher: dict | None, expert: dict, heads) -> dict:
    """Playing action per head: teacher's for heads in `heads`, else the expert's.

    Contract parameters come from the teacher only when the teacher itself signs (otherwise its value is a 0 placeholder)."""
    if not teacher:
        return dict(expert)
    out = dict(expert)
    for h in expert:
        if h in heads and h in teacher and (h not in CONTRACT_PARAMS or teacher["contract"] == CONTRACT_SIGN):
            out[h] = teacher[h]
    return out


def _count(stats: dict, key: str, hit: bool, near: bool = False) -> None:
    s = stats.setdefault("heads", {}).setdefault(key, {"n": 0, "hit": 0, "near1": 0})
    s["n"] += 1
    s["hit"] += int(hit)
    s["near1"] += int(near)


def record_playing(stats: dict, teacher: dict, expert: dict) -> None:
    """Per-head agreement of the expert's greedy choice with the teacher's; contract parameters only where the teacher signs."""
    for h in expert:
        if h in CONTRACT_PARAMS and teacher["contract"] != CONTRACT_SIGN:
            continue
        _count(stats, h, expert[h] == teacher[h], abs(expert[h] - teacher[h]) <= 1 if h in ORDINAL_HEADS else False)
    c = stats.setdefault("contract_confusion", {})
    key = f"teacher{teacher['contract']}_expert{expert['contract']}"
    c[key] = c.get(key, 0) + 1


def record_auction(stats: dict, teacher: dict, expert_store, expert_bid_at_teacher_store, expert_bid_own) -> None:
    a = stats.setdefault("auction", {"polls": 0, "teacher_bids": 0, "expert_bids": 0, "both_bid": 0})
    a["polls"] += 1
    t_bid = teacher["bid"] != BID_PASS
    a["teacher_bids"] += int(t_bid)
    a["expert_bids"] += int(expert_bid_own is not None and expert_bid_own != BID_PASS)
    if t_bid:
        _count(stats, "store", expert_store == teacher["store"])
        a["both_bid"] += int(expert_bid_at_teacher_store not in (None, BID_PASS))
    if expert_bid_at_teacher_store is not None:
        _count(stats, "bid", expert_bid_at_teacher_store == teacher["bid"])


def merge_stats(a: dict, b: dict) -> dict:
    """Recursive sum of nested counter dicts."""
    out = dict(a)
    for k, v in b.items():
        if isinstance(v, dict):
            out[k] = merge_stats(out.get(k, {}), v)
        else:
            out[k] = out.get(k, 0) + v
    return out


def teacher_reference(results: list[dict]) -> float | None:
    """Mean net worth of the teacher focus seats in the bc_only games (= the play-check teacher number)."""
    nw = [s["net_worth"] for r in results if r["variant"] == REFERENCE_VARIANT and not r.get("error")
          for s in r["seats"] if s["role"] == "focus" and s["spec"].startswith("rule:")]
    return statistics.fmean(nw) if nw else None


def agreement_table(stats: dict) -> dict:
    """{head: {n, acc, within1}} from merged counters; within1 only for ordinal heads."""
    out = {}
    for h in HEADS:
        s = stats.get("heads", {}).get(h)
        if s and s["n"]:
            out[h] = {"n": s["n"], "acc": s["hit"] / s["n"],
                      "within1": s["near1"] / s["n"] if h in ORDINAL_HEADS else None}
    return out


def summarize(results: list[dict], reference: float | None = None) -> list[dict]:
    """One row per variant from per-game results ({variant, seed, error?, seats: [{role, spec, net_worth, qualified,
    stores}]}). `reference` = mean teacher net worth (default: the teacher focus seats of the bc_only games)."""
    reference = reference or teacher_reference(results)
    rows = []
    for name in dict.fromkeys(r["variant"] for r in results):
        mine = [r for r in results if r["variant"] == name]
        ok = [r for r in mine if not r.get("error")]
        seats = [s for r in ok for s in r["seats"] if s["role"] == "focus" and s["bc"]]
        errors = sorted({r["error"].strip().splitlines()[-1] for r in mine if r.get("error")})
        mean = statistics.fmean(s["net_worth"] for s in seats) if seats else None
        rows.append({"variant": name, "games": len(ok), "failed": len(mine) - len(ok), "mean_net_worth": mean,
                     "ratio_vs_teacher": mean / reference if mean is not None and reference else None,
                     "qualified": sum(s["qualified"] for s in seats), "seats": len(seats),
                     "mean_stores": statistics.fmean(s["stores"] for s in seats) if seats else None,
                     "errors": errors})
    return rows


def format_table(rows: list[dict], reference: float | None) -> str:
    f = lambda x, spec: "-" if x is None else format(x, spec)  # noqa: E731
    lines = [f"teacher reference mean net worth: {f(reference, ',.0f')}",
             f"{'variant':<22}{'games':>6}{'mean_nw':>12}{'ratio':>8}{'qualified':>11}{'stores':>8}  errors"]
    for r in rows:
        lines.append(f"{r['variant']:<22}{r['games']:>6}{f(r['mean_net_worth'], ',.0f'):>12}"
                     f"{f(r['ratio_vs_teacher'], '.3f'):>8}{str(r['qualified']) + '/' + str(r['seats']):>11}"
                     f"{f(r['mean_stores'], '.2f'):>8}  {'; '.join(r['errors'])[:80]}")
    return "\n".join(lines)


def format_agreement(table: dict) -> str:
    lines = [f"{'head':<10}{'n':>9}{'agree':>8}{'within1':>9}"]
    for h, t in table.items():
        lines.append(f"{h:<10}{t['n']:>9}{t['acc']:>8.3f}{'' if t['within1'] is None else format(t['within1'], '.3f'):>9}")
    return "\n".join(lines)


# ------------------------------------------------------------------------------------------------- bots
class HybridBot:
    """BC expert whose decisions for the heads in `heads` come from the shadowed teacher rule bot.

    Same order of operations as V6ExpertBot (one forward per owned store after the previous store's action was applied)."""

    def __init__(self, team_id: int, expert, teacher, heads=()):
        self.team_id, self.expert, self.teacher, self.heads = team_id, expert, teacher, tuple(heads)
        self.stats: dict = {}

    def decide_auction(self, engine):
        sid_t, amount = self.teacher.decide_auction(engine)
        t, _ = interface.auction_action_from_bid(engine, self.team_id, sid_t, amount)
        store_mask = interface.auction_masks(engine, self.team_id)["store"]
        e_store = e_bid_t = e_bid = None
        if any(store_mask):
            out = self.expert._forward(engine, [0.0] * MAX_SLOTS)
            e_store = self.expert._pick(out["store"], store_mask)
            pick = lambda s: self.expert._pick(out["bid"], interface.bid_mask(engine, self.team_id, s))  # noqa: E731
            e_bid = pick(e_store)
            e_bid_t = e_bid if t["store"] == e_store else pick(t["store"])
        else:
            e_bid_t = BID_PASS
        record_auction(self.stats, t, e_store, e_bid_t, e_bid)
        sid = t["store"] if "store" in self.heads else e_store
        if sid is None:
            return 0, None
        if "bid" in self.heads:
            bid = t["bid"]
        elif sid == e_store:
            bid = e_bid
        else:
            bid = self.expert._pick(self.expert._forward(engine, [0.0] * MAX_SLOTS)["bid"],
                                    interface.bid_mask(engine, self.team_id, sid))
        if bid == BID_PASS:
            return sid, None
        return sid, interface.bid_amounts(engine, self.team_id, sid)[bid]

    def act_playing(self, engine) -> None:
        t_actions, _ = interface.capture_playing(engine, self.team_id, self.teacher)
        owned = sorted(engine.teams[self.team_id].owned_stores)[:MAX_SLOTS]
        for i, sid in enumerate(owned):
            out = self.expert._forward(engine, [float(i == j) for j in range(MAX_SLOTS)])
            masks = interface.playing_masks(engine, self.team_id, sid)
            e = {h: self.expert._pick(out[h], masks[h]) for h in masks}
            t = t_actions.get(sid)
            if t:
                record_playing(self.stats, t, e)
            interface.apply_playing(engine, self.team_id, sid, combine_playing(t, e, self.heads))


_POLICIES: dict = {}


def _policy(path: str):
    if path not in _POLICIES:
        from .policy import ExpertPolicy
        _POLICIES[path] = ExpertPolicy.from_checkpoint(path)
    return _POLICIES[path]


# ------------------------------------------------------------------------------------------------ games
def play_variant_game(task: tuple) -> dict:
    """One game of one variant. Never raises: a failure is returned as {'error': traceback}."""
    group, seed, expert, ckpt, ticks = task
    name, heads, fast = VARIANTS[group]
    res = {"variant": name, "seed": seed}
    try:
        from ..env_v6 import auction_step_ms
        from ..tournament.common import Game, breakdown
        from ..tournament.run import layout
        from .bot import V6ExpertBot
        spec = f"expert:{ckpt}"
        seats = layout([f"rule:{expert}", spec], "mixed", seed)
        bc_seats = [i for i, (s, _) in enumerate(seats) if s == spec]
        game = Game(seed, [f"rule:{expert}" if s == spec else s for s, _ in seats], playing_ticks=ticks)
        for i in bc_seats:
            game.bots[i] = (interface.InterfaceBot(STYLES[expert](i)) if heads is None else
                            HybridBot(i, V6ExpertBot(_policy(ckpt), i), STYLES[expert](i), heads))
        while not game.done:
            if fast and game.engine.phase == AUCTION:
                game.auction_step_ms = auction_step_ms(game.engine)
            game.step()
        res["seats"] = [{"seat": b["team"], "role": seats[b["team"]][1], "spec": seats[b["team"]][0],
                         "bc": b["team"] in bc_seats, "net_worth": b["net_worth"], "qualified": b["qualified"],
                         "stores": b["stores"], "cash": b["cash"]} for b in breakdown(game.engine)]
        stats: dict = {}
        for i in bc_seats:  # on-policy agreement of the greedy expert (decisions of focus and background copies)
            stats = merge_stats(stats, getattr(game.bots[i], "stats", {}))
        res["stats"] = stats
    except Exception:  # noqa: BLE001 - recorded, the run goes on
        res["error"] = traceback.format_exc(limit=6)
    return res


def run(expert: str, ckpt: str, games: int, workers: int, out: Path, groups: list[str], ticks: int) -> dict:
    from .r5 import eval_seeds
    lo, hi = eval_seeds(expert, games)
    tasks = [(g, s, expert, ckpt, ticks) for g in groups for s in range(lo, hi)]
    t0 = time.time()
    if workers > 1:
        with Pool(workers) as pool:
            results = pool.map(play_variant_game, tasks, chunksize=1)
    else:
        results = [play_variant_game(t) for t in tasks]
    reference = teacher_reference(results)
    rows = summarize(results, reference)
    agreement = {}
    for r in results:
        if not r.get("error"):
            agreement[r["variant"]] = merge_stats(agreement.get(r["variant"], {}), r["stats"])
    report = {"expert": expert, "ckpt": str(ckpt), "seeds": [lo, hi], "ticks": ticks, "groups": groups,
              "seconds": round(time.time() - t0, 1), "teacher_reference_mean": reference, "variants": rows,
              "agreement": {v: agreement_table(s) for v, s in agreement.items()},
              "auction": {v: s.get("auction") for v, s in agreement.items()},
              "contract_confusion": {v: s.get("contract_confusion") for v, s in agreement.items()},
              "errors": {f"{r['variant']}:{r['seed']}": r["error"] for r in results if r.get("error")}}
    out.mkdir(parents=True, exist_ok=True)
    (out / "diagnose.json").write_text(json.dumps(report, indent=1))
    print(format_table(rows, reference))
    for v in ("bc_only", "bc_only_fastpoll"):
        if v in report["agreement"]:
            print(f"\non-policy agreement expert vs teacher ({v}); auction {report['auction'][v]}; "
                  f"contract confusion {report['contract_confusion'][v]}\n{format_agreement(report['agreement'][v])}")
    return report


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--expert", required=True)
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--games", type=int, default=20)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", required=True)
    ap.add_argument("--groups", default=",".join(VARIANTS), help="comma list of " + "/".join(VARIANTS))
    ap.add_argument("--ticks", type=int, default=200, help="playing ticks; 200 = the play-check, datagen used 50")
    a = ap.parse_args(argv)
    groups = [g for g in a.groups.split(",") if g]
    bad = [g for g in groups if g not in VARIANTS]
    if bad:
        ap.error(f"unknown groups {bad}")
    if "none" not in groups:
        groups.insert(0, "none")  # the reference (teacher focus seats) comes from the bc_only games
    run(a.expert, a.ckpt, a.games, a.workers, Path(a.out), groups, a.ticks)


if __name__ == "__main__":
    main()
