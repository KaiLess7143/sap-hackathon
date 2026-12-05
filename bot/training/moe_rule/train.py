"""Rule-bot MoE: counterfactual labels -> router warm start -> PPO-clip fine-tune -> eval -> numpy export.

python -m bot.training.moe_rule.train bench  --games 4
python -m bot.training.moe_rule.train labels --out DIR --minutes 18
python -m bot.training.moe_rule.train warm   --labels DIR/labels.npz --out DIR
python -m bot.training.moe_rule.train rl     --init DIR/warm.pt --out DIR --minutes 25
python -m bot.training.moe_rule.train eval   --agents raw:champion,raw:two_store,moe:A.npz --out DIR --seeds 50

Games: 20 teams, playing_ticks T (training mix {100..1000}, eval 500/200/1000), segment k = max(10, T//20), every seat a `raw:` rule bot (what runs live), 10 s auction rounds.
Labels: at a segment start of a game whose agent seat switches experts at random, the whole game is deep-copied and each
expert plays the seat for the next H ticks (auction state: the auction + H ticks); label = net worth gain.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import statistics
import time
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from bot.training import interface
from bot.training.moe_rule.bot import NumpyRouter, RandomRouter, RuleMoEBot
from bot.training.moe_rule.common import (EVAL_LOBBIES, EXPERTS, HELD_OUT_SEEDS, HORIZONS, HZ_DIM, K, TEAMS, TRAIN_SEED0,
                                          lobby_specs, seg_len, train_lobby, with_horizon)
from bot.training.simulator.engine import AUCTION
from bot.training.simulator.rival_styles import STYLES
from bot.training.tournament.common import Game, breakdown



# ------------------------------------------------------------------ games

def horizon_for(seed: int) -> int:
    return HORIZONS[random.Random(f"T{seed}").randrange(len(HORIZONS))]


def new_game(kind: str, seed: int, bot_factory, ticks: int) -> tuple[Game, object, int]:
    seat = seed % TEAMS
    game = Game(seed, lobby_specs(kind, seed, "raw:champion"), playing_ticks=ticks)
    bot = bot_factory(seat)
    game.bots[seat] = bot
    return game, bot, seat


def result_row(game: Game, seat: int) -> dict:
    rows = breakdown(game.engine)
    r = rows[seat]
    others = [x["net_worth"] for x in rows if x["team"] != seat]
    return {"net_worth": r["net_worth"], "rank": r["rank"], "qualified": r["qualified"], "stores": r["stores"],
            "others_mean": statistics.fmean(others), "others_sd": statistics.pstdev(others)}


def make_agent_bot(label: str, seat: int):
    """`raw:<style>` or `moe:<npz>` (argmax router)."""
    kind, _, name = label.partition(":")
    if kind == "raw":
        return STYLES[name](seat)
    if kind == "moe":
        return RuleMoEBot(seat, NumpyRouter.load(name))
    raise ValueError(label)


# ----------------------------------------------------------------- labels

def label_game(task) -> dict:
    seed, kind, n_play = task
    rng, T = random.Random(seed), horizon_for(seed)
    SEG, horizon = seg_len(T), max(40, T // 5)  # horizon = 100 ticks at T=500
    game, bot, seat = new_game(kind, seed, lambda s: RuleMoEBot(s, RandomRouter(), sample=True,
                                                                  rng=random.Random(seed), record=False), T)
    play_ticks = set(rng.sample(range(0, T, SEG), min(n_play, len(range(0, T, SEG)))))
    toks, masks, gains, phases, ticks = [], [], [], [], []
    while not game.done:
        e = game.engine
        if bot.due(e) and (e.phase == AUCTION or e.tick in play_ticks):
            obs = interface.encode(e, seat)
            base, target = e.net_worth(seat), (horizon if e.phase == AUCTION else min(T, e.tick + horizon))
            g_row = []
            for name in EXPERTS:
                g = game.copy()
                g.bots[seat] = STYLES[name](seat)
                while not g.done and (g.engine.phase == AUCTION or g.engine.tick < target):
                    g.step()
                g_row.append(g.engine.net_worth(seat) - base)
            toks.append(with_horizon(np.asarray(obs.tokens, np.float32), T, e.tick))
            masks.append(np.asarray(obs.token_mask, bool))
            gains.append(g_row)
            phases.append(e.phase == AUCTION)
            ticks.append(e.tick)
        game.step()
    return {"tokens": toks, "masks": masks, "gains": gains, "auction": phases, "tick": ticks, "kind": kind, "seed": seed, "T": T}


def cmd_labels(a) -> None:
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(1)
    t0, res, seed = time.time(), [], TRAIN_SEED0
    with Pool(a.workers) as pool:
        while time.time() - t0 < a.minutes * 60:
            tasks = []
            for _ in range(a.workers * 2):
                assert seed not in HELD_OUT_SEEDS
                tasks.append((seed, train_lobby(rng), a.states))
                seed += 1
            res += pool.map(label_game, tasks, chunksize=1)
            print(f"labels: {len(res)} games {sum(len(r['gains']) for r in res)} states {time.time() - t0:.0f}s", flush=True)
    tok = np.stack([t for r in res for t in r["tokens"]])
    n = len(tok)
    np.savez_compressed(out / "labels.npz", tokens=tok, masks=np.stack([m for r in res for m in r["masks"]]),
                        gains=np.asarray([g for r in res for g in r["gains"]], np.float32),
                        auction=np.asarray([p for r in res for p in r["auction"]]),
                        tick=np.asarray([t for r in res for t in r["tick"]]),
                        kind=np.asarray([r["kind"] for r in res for _ in r["gains"]]),
                        T=np.asarray([r["T"] for r in res for _ in r["gains"]]))
    s = time.time() - t0
    print(f"labels: {n} states from {len(res)} games in {s:.0f}s ({len(res) / s:.3f} labeled games/s, "
          f"{n / s:.2f} states/s, each state = {K} playouts of up to T/5 ticks)")
    g = np.asarray([x for r in res for x in r["gains"]])
    cnt = Counter(g.argmax(1).tolist())
    print("best-expert histogram:", {EXPERTS[i]: cnt[i] for i in sorted(cnt)})


# ------------------------------------------------------------------ model

def build_model():
    import torch
    import torch.nn as nn
    from bot.training.moe.model import D, ContextEncoder

    class RuleRouter(nn.Module):
        def __init__(self):
            super().__init__()
            self.encoder, self.head, self.value = ContextEncoder(), nn.Linear(D, K), nn.Linear(D, 1)
            self.encoder.proj = nn.Linear(interface.TOKEN_DIM + HZ_DIM, D)  # + horizon features

        def forward(self, tokens, mask):
            ctx, _ = self.encoder(tokens, mask)
            return self.head(ctx), self.value(ctx).squeeze(-1)

    return RuleRouter()


def export_npz(model, path: str) -> None:
    sd = {k: v.detach().cpu().numpy() for k, v in model.state_dict().items() if not k.startswith("value.")}
    np.savez(path, names=np.asarray(EXPERTS), **sd)


def check_equiv(model, npz: str, n: int = 24) -> float:
    """Max |logit| difference torch vs numpy on real observations (CPU float32)."""
    import copy
    import torch
    m = copy.deepcopy(model).cpu().eval()
    router = NumpyRouter.load(npz)
    game, bot, seat = new_game("mixed", 123, lambda s: RuleMoEBot(s, RandomRouter(), record=False), 200)
    worst = 0.0
    while not game.done and n > 0:
        if game.engine.tick % 10 == 0:
            obs = interface.encode(game.engine, seat)
            tok, mask = with_horizon(np.asarray(obs.tokens, np.float32), 200, game.engine.tick), np.asarray(obs.token_mask, bool)
            with torch.no_grad():
                ref = m(torch.from_numpy(tok)[None], torch.from_numpy(mask)[None])[0][0].numpy()
            worst = max(worst, float(np.abs(ref - router.logits(tok, mask)).max()))
            n -= 1
        game.step()
    print(f"numpy-vs-torch max |logit diff| = {worst:.2e}")
    assert worst < 1e-3, worst
    return worst


def cmd_warm(a) -> None:
    import torch
    import torch.nn.functional as F
    torch.manual_seed(0)
    z = np.load(a.labels)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    tok, mask = torch.from_numpy(z["tokens"]).to(dev), torch.from_numpy(z["masks"]).to(dev)
    gains = torch.from_numpy(z["gains"]).to(dev)
    zg = (gains - gains.mean(1, keepdim=True)) / (gains.std(1, keepdim=True) + 1e-6)
    target = (zg / a.tau).softmax(1) if a.tau > 0 else F.one_hot(gains.argmax(1), K).float()
    n = len(tok)
    perm = torch.from_numpy(np.random.RandomState(0).permutation(n)).to(dev)
    val, tr = perm[: max(1, n // 6)], perm[max(1, n // 6):]
    model = build_model().to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=1e-2)

    def evaluate(idx):
        model.eval()
        with torch.no_grad():
            lg = model(tok[idx], mask[idx])[0]
            ce = -(target[idx] * lg.log_softmax(-1)).sum(-1).mean().item()
            pick = lg.argmax(1)
            got = gains[idx].gather(1, pick[:, None]).squeeze(1)
            return {"ce": round(ce, 3), "top1": round((pick == gains[idx].argmax(1)).float().mean().item(), 3),
                    "gain_pick": round(got.mean().item()), "gain_best": round(gains[idx].max(1).values.mean().item()),
                    "gain_uniform": round(gains[idx].mean().item())}

    for ep in range(a.epochs):
        model.train()
        p = tr[torch.randperm(len(tr), device=dev)]
        for i in range(0, len(p), a.batch):
            b = p[i:i + a.batch]
            loss = -(target[b] * model(tok[b], mask[b])[0].log_softmax(-1)).sum(-1).mean()
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
        if ep % 5 == 4 or ep == a.epochs - 1:
            print(f"epoch {ep + 1} train {evaluate(tr)} val {evaluate(val)}", flush=True)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), out / "warm.pt")
    export_npz(model, str(out / "warm.npz"))
    check_equiv(model, str(out / "warm.npz"))
    print(f"states {n} (val {len(val)}); chance top1 {1 / K:.3f}; always-champion gain "
          f"{round(gains[val][:, 0].mean().item())}")


# --------------------------------------------------------------------- RL

def rl_game(task) -> dict:
    weights, seed, kind, temperature = task
    router = NumpyRouter(weights)
    game, bot, seat = new_game(kind, seed, lambda s: RuleMoEBot(s, router, sample=True, rng=random.Random(seed),
                                                                  temperature=temperature), horizon_for(seed))
    game.run()
    r = result_row(game, seat)
    z = (r["net_worth"] - r["others_mean"]) / (r["others_sd"] + 1.0)
    reward = max(-3.0, min(3.0, z)) - (0.0 if r["qualified"] else 1.0)
    return {"trace": bot.trace, "reward": reward, "row": r, "kind": kind}


def cmd_rl(a) -> None:
    import torch
    torch.manual_seed(0)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model = build_model().to(dev)
    model.load_state_dict(torch.load(a.init, map_location=dev))
    opt = torch.optim.Adam(model.parameters(), lr=a.lr)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rng, seed, t0, it = random.Random(7), TRAIN_SEED0 + 100000, time.time(), 0
    log = open(out / "metrics.jsonl", "a")
    with Pool(a.workers) as pool:
        while time.time() - t0 < a.minutes * 60:
            w = {k: v.detach().cpu().numpy() for k, v in model.state_dict().items() if not k.startswith("value.")}
            tasks = []
            for _ in range(a.games):
                assert seed not in HELD_OUT_SEEDS
                tasks.append((w, seed, train_lobby(rng), a.temperature))
                seed += 1
            games = pool.map(rl_game, tasks, chunksize=1)
            segs = [(t, g["reward"]) for g in games for t in g["trace"]]
            tok = torch.from_numpy(np.stack([t["tokens"] for t, _ in segs])).to(dev)
            msk = torch.from_numpy(np.stack([t["mask"] for t, _ in segs])).to(dev)
            act = torch.tensor([t["idx"] for t, _ in segs], device=dev)
            ret = torch.tensor([r for _, r in segs], dtype=torch.float32, device=dev)
            with torch.no_grad():
                lg0, _ = model(tok, msk)
                old = (lg0 / a.temperature).log_softmax(-1).gather(1, act[:, None]).squeeze(1)
            for _ in range(a.epochs):
                lg, v = model(tok, msk)
                lp_all = (lg / a.temperature).log_softmax(-1)
                lp = lp_all.gather(1, act[:, None]).squeeze(1)
                adv = (ret - v.detach())
                adv = (adv - adv.mean()) / (adv.std() + 1e-6)
                ratio = (lp - old).exp()
                pg = -torch.min(ratio * adv, ratio.clamp(0.8, 1.2) * adv).mean()
                ent = -(lp_all.exp() * lp_all).sum(-1).mean()
                loss = pg + 0.5 * ((v - ret) ** 2).mean() - a.entropy * ent
                opt.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step()
            it += 1
            rec = {"iter": it, "elapsed_s": round(time.time() - t0), "games": it * a.games,
                   "reward": round(float(np.mean([g["reward"] for g in games])), 3),
                   "net_worth": round(float(np.mean([g["row"]["net_worth"] for g in games]))),
                   "rank": round(float(np.mean([g["row"]["rank"] for g in games])), 2),
                   "qualified": round(float(np.mean([g["row"]["qualified"] for g in games])), 2),
                   "entropy": round(ent.item(), 3), "value_mse": round(((v - ret) ** 2).mean().item(), 3)}
            log.write(json.dumps(rec) + "\n")
            log.flush()
            print(rec, flush=True)
    torch.save(model.state_dict(), out / "final.pt")
    export_npz(model, str(out / "final.npz"))
    check_equiv(model, str(out / "final.npz"))
    s = time.time() - t0
    print(f"rl: {it * a.games} games in {s:.0f}s ({it * a.games / s:.3f} games/s incl. updates)")


# ------------------------------------------------------------------- eval

def eval_game(task) -> dict:
    label, kind, seed, T = task
    game, bot, seat = new_game(kind, seed, lambda s: make_agent_bot(label, s), T)
    game.run()
    r = result_row(game, seat)
    r.update(agent=label, lobby=kind, seed=seed, T=T, picks=[(t["phase"] == AUCTION, t["idx"]) for t in getattr(bot, "trace", [])])
    return r


def cmd_eval(a) -> None:
    agents = a.agents.split(",")
    Ts = [int(t) for t in a.ticks.split(",")]
    pools = (list(range(5000, 5000 + a.seeds)), list(range(10000, 10000 + a.seeds)))  # held-out seeds
    pick = {"mixed": 0, "crowd:champion": 1, "crowd:sniper": 0, "heldout": 1}
    tasks = []
    for T in Ts:
        n = a.seeds if T == 500 else a.other_seeds
        tasks += [(ag, kind, s, T) for kind in EVAL_LOBBIES for s in pools[pick[kind]][:n] for ag in agents]
    t0 = time.time()
    with Pool(a.workers) as pool:
        rows = pool.map(eval_game, tasks, chunksize=2)
    sec = time.time() - t0
    by = defaultdict(dict)
    for r in rows:
        by[(r["T"], r["lobby"], r["agent"])][r["seed"]] = r
    ref = agents[0]
    lines = [f"# Rule-MoE eval: {len(tasks)} games in {sec:.0f}s ({len(tasks) / sec:.2f} games/s), held-out seeds, "
             f"paired vs `{ref}`", "",
             "| T | lobby | agent | games | mean net worth | diff vs ref | mean rank | qualified | stores |",
             "|---|---|---|---|---|---|---|---|---|"]
    for T in Ts:
        for kind in EVAL_LOBBIES:
            for ag in agents:
                rs, rr = by[(T, kind, ag)], by[(T, kind, ref)]
                d = statistics.fmean([rs[s]["net_worth"] - rr[s]["net_worth"] for s in rs])
                v = list(rs.values())
                lines.append(f"| {T} | {kind} | {ag} | {len(v)} | {statistics.fmean(x['net_worth'] for x in v):.0f} | {d:+.0f} | "
                             f"{statistics.fmean(x['rank'] for x in v):.2f} | {statistics.fmean(x['qualified'] for x in v):.2f} | "
                             f"{statistics.fmean(x['stores'] for x in v):.2f} |")
    for ag in agents:
        if not ag.startswith("moe:"):
            continue
        lines += ["", f"## Expert usage of `{ag}` (share of segments; auction = 1 segment per game)", "",
                  "| T | lobby | phase | " + " | ".join(EXPERTS) + " |", "|---|---|---|" + "---|" * K]
        for T in Ts:
            for kind in EVAL_LOBBIES:
                for ph, name in ((True, "auction"), (False, "playing")):
                    c = Counter(i for r in by[(T, kind, ag)].values() for p, i in r["picks"] if p == ph)
                    tot = max(1, sum(c.values()))
                    lines.append(f"| {T} | {kind} | {name} | " + " | ".join(f"{100 * c[i] / tot:.0f}%" for i in range(K)) + " |")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.md").write_text("\n".join(lines) + "\n")
    (out / "games.json").write_text(json.dumps([{k: v for k, v in r.items() if k != "picks"} for r in rows]))
    print("\n".join(lines))


def cmd_bench(a) -> None:
    for T in (200, 500, 1000):
        for label, make in (("champion", lambda s: STYLES["champion"](s)),
                            ("moe-random", lambda s: RuleMoEBot(s, RandomRouter(), sample=True, record=False))):
            t0 = time.time()
            for seed in range(a.games):
                game, _, _ = new_game("mixed", seed, make, T)
                game.run()
            s = time.time() - t0
            print(f"bench {label} T={T}: {a.games / s:.3f} games/s single process ({s / a.games:.2f} s/game, 20 teams)")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = os.cpu_count() or 2

    def add(name, fn, **defaults):
        p = sub.add_parser(name)
        p.set_defaults(fn=fn)
        p.add_argument("--workers", type=int, default=w)
        for k, v in defaults.items():
            p.add_argument("--" + k.replace("_", "-"), type=type(v), default=v)
        return p

    add("bench", cmd_bench, games=3)
    add("labels", cmd_labels, out="/content/moerule", minutes=18.0, states=4)
    add("warm", cmd_warm, labels="/content/moerule/labels.npz", out="/content/moerule", epochs=60, batch=64, lr=3e-4, tau=0.5)
    add("rl", cmd_rl, init="/content/moerule/warm.pt", out="/content/moerule", minutes=25.0, games=16, epochs=4, lr=3e-5,
        temperature=1.0, entropy=0.01)
    add("eval", cmd_eval, agents="raw:champion,raw:two_store", out="/content/moerule/eval", seeds=50, other_seeds=20,
        ticks="500,200,1000")
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
