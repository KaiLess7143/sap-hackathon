"""PPO fine-tune of a v6 expert with a KL anchor to its frozen BC copy (train-strategy-experts task 3.1, D3, D4).

    python -m bot.training.experts.ppo_kl --strategy multi_supplier --bc runs/experts/bc.pt --out runs/ppo/ms \
        [--updates 100 --samples 16384 --epochs 4 --minibatch 1024 --beta 0.1 --lr 3e-5 --workers N --seed 0 \
         --max-minutes M --resume --metrics m.json --v5 a.pt b.pt]

loss = -clipped surrogate + value_coef * value loss - entropy_coef * entropy + beta * KL(pi || BC), the KL summed
over the heads the decision used (masked choices excluded). Reward comes from `SpiceRushV6Env` unchanged.
Advantages: GAE per episode, normalised separately for auction and playing decisions.

Rollouts run in spawned worker processes (CPU copy of the policy, one torch thread each; weights are sent as numpy
arrays every update); the learner updates on CUDA when available. With --workers 1 rollouts run in-process.
Episode seeds start at 20000 so they never touch the evaluation ranges 5000:5050 and 10000:10050.

Files in --out: ppo_last.pt (resume point, written atomically after every update), ppo_best.pt (policy that produced
the best moving-average net worth), state.json {done, update, ...}.
"""
from __future__ import annotations

import argparse
import copy
import json
import multiprocessing as mp
import os
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

from .. import interface
from ..checkpoint import v6_payload, validate_v6
from ..env_v6 import SpiceRushV6Env
from ..interface import BID_PASS, CONTRACT_SIGN, HEADS
from ..simulator.engine import AUCTION
from ..simulator.rival_styles import STYLES
from .policy import ExpertPolicy, masked_logits

HELD_OUT = ("style_switcher", "zone_portfolio", "fast_adaptive")  # evaluate-candidates; never rivals here
SEED_BASE = 20_000  # keeps clear of 5000:5050 and 10000:10050
HEAD_NAMES = list(HEADS)
MASK_OFFSETS = {h: sum(HEADS[k] for k in HEAD_NAMES[:i]) for i, h in enumerate(HEAD_NAMES)}
MASK_WIDTH = sum(HEADS.values())
SIGN_HEADS = ("supplier", "markup", "quantity", "duration")  # only matter when contract == SIGN


def default_roster(strategy: str, v5_paths=()) -> list[str]:
    """D4: STYLES minus the strategy minus the held-out styles, plus v5 checkpoints that exist (others skipped)."""
    roster = [f"rule:{s}" for s in STYLES if s != strategy and s not in HELD_OUT]
    return roster + [f"v5:{p}" for p in v5_paths if p and os.path.exists(p)]


# --------------------------------------------------------------------------- rollouts (worker side)

def _sample(dist):
    a = dist.sample()
    return int(a), dist.log_prob(a)


def _gae(rewards, values, gamma, lam):
    adv, last = np.zeros(len(rewards), dtype=np.float32), 0.0
    for t in reversed(range(len(rewards))):
        nxt = values[t + 1] if t + 1 < len(rewards) else 0.0  # episode ends: no bootstrap
        delta = rewards[t] + gamma * nxt - values[t]
        last = delta + gamma * lam * last
        adv[t] = last
    return adv, adv + np.asarray(values, dtype=np.float32)


@torch.no_grad()
def _decide(policy: ExpertPolicy, obs, info):
    """Samples one decision. Returns (env action, mask row, active flags, joint log-prob, value, slot)."""
    auction = info["phase"] == AUCTION
    slot = [0.0] * interface.MAX_SLOTS if auction else [float(i == info["slot"]) for i in range(interface.MAX_SLOTS)]
    out = policy(torch.tensor([obs.flat], dtype=torch.float32), torch.tensor([slot]))
    masks, act, logp = {}, {h: 0 for h in HEAD_NAMES}, 0.0
    active = {h: False for h in HEAD_NAMES}

    def pick(h, mask):
        nonlocal logp
        masks[h], active[h] = list(mask), True
        act[h], lp = _sample(ExpertPolicy.head_distribution(out[h][0], torch.tensor(mask)))
        logp += float(lp)

    if auction:
        pick("store", info["masks"]["store"])
        pick("bid", info["bid_mask"](act["store"]))
        action = {"store": act["store"], "bid": act["bid"]}
    else:
        m = info["masks"]
        pick("price", m["price"])
        pick("contract", m["contract"])
        if act["contract"] == CONTRACT_SIGN:
            for h in SIGN_HEADS:
                pick(h, m[h])
        action = {h: act[h] for h in ("price", "contract", *SIGN_HEADS)}
    row = np.concatenate([np.array(masks.get(h, [True] * HEADS[h]), dtype=bool) for h in HEAD_NAMES])
    return (action, row, np.array([active[h] for h in HEAD_NAMES]), logp, float(out["value"][0]),
            np.array(slot, dtype=np.float32), np.array([act[h] for h in HEAD_NAMES], dtype=np.int64),
            np.array(obs.flat, dtype=np.float32))


def run_episode(policy: ExpertPolicy, env: SpiceRushV6Env, roster: list, seed: int, gamma: float, lam: float):
    """One full game with the learner in a random seat. Returns (trajectory dict of arrays, episode stats)."""
    torch.manual_seed(seed)
    env.rng = random.Random(seed)
    env.roster = random.Random(seed ^ 0x5EED).sample(roster, len(roster))  # new rival order every episode
    try:
        obs, info = env.reset(seed)
    except StopIteration:  # no decision at all (cannot happen on a fresh map, but never crash a worker)
        return None, None
    cols = {k: [] for k in ("flat", "slot", "phase", "act", "active", "mask", "logp", "value", "reward")}
    done = False
    while not done:
        action, row, active, logp, value, slot, acts, flat = _decide(policy, obs, info)
        cols["flat"].append(flat), cols["slot"].append(slot), cols["phase"].append(int(info["phase"] != AUCTION))
        cols["act"].append(acts), cols["active"].append(active), cols["mask"].append(row)
        cols["logp"].append(logp), cols["value"].append(value)
        obs, reward, done, info = env.step(action)
        cols["reward"].append(reward)
    adv, ret = _gae(cols["reward"], cols["value"], gamma, lam)
    traj = {k: np.stack(cols[k]) for k in ("flat", "slot", "act", "active", "mask")}
    traj.update(phase=np.array(cols["phase"], dtype=np.int64), logp=np.array(cols["logp"], dtype=np.float32),
                adv=adv, ret=ret)
    stats = {"net_worth": float(info["net_worth"]), "ret": float(sum(cols["reward"])), "steps": len(adv),
             "no_store": not env.engine.teams[env.seat].owned_stores}
    return traj, stats


_WORKER: dict = {}


def _init_worker():
    torch.set_num_threads(1)


def rollout_job(job: dict) -> dict:
    """Runs whole episodes until `quota` decisions are collected. Safe in a spawned process or in-process."""
    hidden = job["hidden"]
    if _WORKER.get("hidden") != hidden:
        _WORKER["policy"], _WORKER["hidden"] = ExpertPolicy(hidden), hidden
    policy = _WORKER["policy"]
    policy.load_state_dict({k: torch.from_numpy(v) for k, v in job["state"].items()})
    policy.eval()
    env = SpiceRushV6Env(job["roster"], seed=0, **job["env_kwargs"])
    trajs, stats, n = [], [], 0
    for j in range(1000):
        if n >= job["quota"]:
            break
        t, s = run_episode(policy, env, job["roster"], job["seed0"] + j, job["gamma"], job["lam"])
        if t is not None:
            trajs.append(t), stats.append(s)
            n += s["steps"]
    out = {k: np.concatenate([t[k] for t in trajs]) for k in trajs[0]} if trajs else {}
    out["episodes"] = stats
    return out


# --------------------------------------------------------------------------- learner

def normalize_advantages(adv: torch.Tensor, phase: torch.Tensor, eps: float = 1e-8) -> torch.Tensor:
    """Zero mean, unit std inside each phase (0 = auction, 1 = playing) separately."""
    out = torch.zeros_like(adv)
    for p in (0, 1):
        m = phase == p
        if m.sum() == 0:
            continue
        a = adv[m]
        out[m] = (a - a.mean()) / (a.std(unbiased=False) + eps) if m.sum() > 1 else a - a.mean()
    return out


def head_terms(policy: ExpertPolicy, bc: ExpertPolicy, batch: dict) -> dict:
    """Per-sample joint log-prob of the taken action, entropy, KL(pi || bc) (summed over active heads), value."""
    flat, slot = batch["flat"], batch["slot"]
    out = policy(flat, slot)
    with torch.no_grad():
        ref = bc(flat, slot)
    logp = ent = kl = 0.0
    for i, h in enumerate(HEAD_NAMES):
        act = batch["active"][:, i]
        w = act.float()
        o = MASK_OFFSETS[h]
        mask = batch["mask"][:, o:o + HEADS[h]] | ~act[:, None]  # inactive rows: any mask, weighted 0
        lp_all = F.log_softmax(masked_logits(out[h], mask), -1)
        lq_all = F.log_softmax(masked_logits(ref[h], mask), -1)
        p = lp_all.exp()
        zero = torch.zeros_like(p)
        logp = logp + w * lp_all.gather(1, batch["act"][:, i:i + 1]).squeeze(1)
        ent = ent - w * torch.where(mask, p * lp_all, zero).sum(-1)
        kl = kl + w * torch.where(mask, p * (lp_all - lq_all), zero).sum(-1)
    return {"logp": logp, "entropy": ent, "kl": kl, "value": out["value"]}


def ppo_update(policy, bc, optimizer, data: dict, cfg: dict, device, gen: torch.Generator, value_only: bool) -> dict:
    n = data["flat"].shape[0]
    adv = normalize_advantages(data["adv"], data["phase"])
    stats = {"kl": [], "entropy": [], "policy_loss": [], "value_loss": []}
    policy.train()
    for _ in range(cfg["epochs"]):
        perm = torch.randperm(n, generator=gen)
        for s in range(0, n, cfg["minibatch"]):
            idx = perm[s:s + cfg["minibatch"]]
            mb = {k: data[k][idx].to(device) for k in ("flat", "slot", "act", "active", "mask", "logp", "ret")}
            a = adv[idx].to(device)
            t = head_terms(policy, bc, mb)
            vloss = F.smooth_l1_loss(t["value"], mb["ret"])
            ratio = (t["logp"] - mb["logp"]).exp()
            ploss = -torch.min(ratio * a, ratio.clamp(1 - cfg["clip"], 1 + cfg["clip"]) * a).mean()
            kl, ent = t["kl"].mean(), t["entropy"].mean()
            loss = cfg["value_coef"] * vloss if value_only else (
                ploss + cfg["value_coef"] * vloss - cfg["entropy_coef"] * ent + cfg["beta"] * kl)
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(policy.parameters(), cfg["max_grad_norm"])
            optimizer.step()
            for k, v in (("kl", kl), ("entropy", ent), ("policy_loss", ploss), ("value_loss", vloss)):
                stats[k].append(float(v))
    return {k: float(np.mean(v)) for k, v in stats.items()}


def _cpu_state(policy) -> dict:
    return {k: v.detach().cpu().numpy().copy() for k, v in policy.state_dict().items()}


def _atomic_save(obj, path: Path) -> None:
    tmp = path.with_name(path.name + ".tmp")
    torch.save(obj, tmp)
    os.replace(tmp, path)


def _write_json(path: Path, obj) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1))
    os.replace(tmp, path)


def _to_batch(results: list[dict]) -> tuple[dict, list[dict]]:
    parts = [r for r in results if "flat" in r]
    eps = [e for r in results for e in r["episodes"]]
    if not parts:
        raise RuntimeError("rollout produced no decisions")
    data = {k: torch.from_numpy(np.concatenate([r[k] for r in parts])) for k in
            ("flat", "slot", "phase", "act", "active", "mask", "logp", "adv", "ret")}
    return data, eps


def train(strategy: str, bc: str, out: str, updates: int = 100, samples: int = 16384, epochs: int = 4,
          minibatch: int = 1024, beta: float = 0.1, lr: float = 3e-5, workers: int | None = None, seed: int = 0,
          max_minutes: float | None = None, resume: bool = False, metrics: str | None = None,
          kl_limit: float = 1.0, drop_limit: float = 0.5, ma_window: int = 5, value_warmup: int = 2,
          value_lr: float = 1e-3, gamma: float = 0.999, lam: float = 0.95, clip: float = 0.2,
          value_coef: float = 0.5, entropy_coef: float = 0.01, max_grad_norm: float = 0.5,
          roster: list | None = None, v5: list | None = None, env_kwargs: dict | None = None, log=print) -> dict:
    t_start = time.time()
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    last_path, best_path, state_path = out_dir / "ppo_last.pt", out_dir / "ppo_best.pt", out_dir / "state.json"
    workers = max(1, workers or os.cpu_count() or 1)
    roster = roster or default_roster(strategy, v5 or [])
    env_kwargs = env_kwargs or {}
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    bc_state = torch.load(bc, map_location="cpu")
    validate_v6(bc_state)
    anchor = ExpertPolicy.from_checkpoint(bc_state).to(device).eval()  # frozen BC copy
    for p in anchor.parameters():
        p.requires_grad_(False)
    policy = copy.deepcopy(anchor).to(device)
    for p in policy.parameters():
        p.requires_grad_(True)
    hidden = policy.hidden
    groups = [{"params": [p for n, p in policy.named_parameters() if not n.startswith("value_head")], "lr": lr},
              {"params": list(policy.value_head.parameters()), "lr": value_lr}]
    optimizer = torch.optim.Adam(groups)

    cfg = dict(updates=updates, samples=samples, epochs=epochs, minibatch=minibatch, beta=beta, lr=lr, seed=seed,
               kl_limit=kl_limit, drop_limit=drop_limit, ma_window=ma_window, value_warmup=value_warmup,
               value_lr=value_lr, gamma=gamma, lam=lam, clip=clip, value_coef=value_coef,
               entropy_coef=entropy_coef, max_grad_norm=max_grad_norm, roster=roster, env_kwargs=env_kwargs)
    history, best_ma, best_update, start = [], -float("inf"), -1, 0
    if resume and last_path.exists():
        st = torch.load(last_path, map_location="cpu")
        validate_v6(st)
        policy.load_state_dict(st["model"])
        if st.get("optimizer"):
            optimizer.load_state_dict(st["optimizer"])
        start = st["update"]
        ex = st["extra"]
        history, best_ma, best_update = ex["history"], ex["best_ma"], ex["best_update"]
        log(f"resume from update {start}")
    if resume and state_path.exists() and json.loads(state_path.read_text()).get("reason") == "collapse":
        log("previous run stopped on the collapse guard; ppo_best.pt is the result, nothing to do")
        return _finish(history, best_ma, start, "collapse", metrics, state_path, True)

    pool = None
    if workers > 1:
        pool = mp.get_context("spawn").Pool(workers, initializer=_init_worker)
    seed0 = SEED_BASE + seed * 10_000_000
    quota = -(-samples // workers)
    base_extra = {**{k: v for k, v in bc_state.get("extra", {}).items() if k not in ("history",)},
                  "strategy": strategy, "hidden": hidden, "bc_checkpoint": str(bc)}
    reason, saved = "max_updates", start
    try:
        for u in range(start, updates):
            t0 = time.time()
            state = _cpu_state(policy)
            jobs = [dict(state=state, hidden=hidden, roster=roster, env_kwargs=env_kwargs, quota=quota, gamma=gamma,
                         lam=lam, seed0=seed0 + u * 100_000 + w * 1000) for w in range(workers)]
            results = pool.map(rollout_job, jobs, chunksize=1) if pool else [rollout_job(jobs[0])]
            data, eps = _to_batch(results)
            nw = float(np.mean([e["net_worth"] for e in eps]))
            window = [h["net_worth"] for h in history[-(ma_window - 1):]] + [nw] if ma_window > 1 else [nw]
            ma = float(np.mean(window))
            if ma > best_ma:  # `state` is the policy that produced these episodes
                best_ma, best_update = ma, u
                _atomic_save(v6_payload({k: torch.from_numpy(v) for k, v in state.items()}, None, u, cfg, "expert",
                                        {**base_extra, "best_ma": ma, "best_update": u}), best_path)
            warm = u < value_warmup
            for n_, p in policy.named_parameters():
                p.requires_grad_(not warm or n_.startswith("value_head"))
            gen = torch.Generator().manual_seed(seed * 1_000_003 + u)
            res = ppo_update(policy, anchor, optimizer, data, cfg, device, gen, value_only=warm)
            rec = {"update": u + 1, "net_worth": nw, "ma": ma, "ret": float(np.mean([e["ret"] for e in eps])),
                   "kl": res["kl"], "entropy": res["entropy"], "episodes": len(eps), "steps": int(data["flat"].shape[0]),
                   "no_store": sum(e["no_store"] for e in eps), "wall_s": round(time.time() - t0, 1),
                   "value_loss": res["value_loss"], "policy_loss": res["policy_loss"]}
            history.append(rec)
            log(f"update {rec['update']} nw {nw:.1f} kl {res['kl']:.5f} ent {res['entropy']:.3f} "
                f"eps {rec['episodes']} steps {rec['steps']} wall {rec['wall_s']}s" + (" [value warmup]" if warm else ""))
            collapsed = (not warm and res["kl"] > kl_limit) or (best_ma > 0 and ma < (1 - drop_limit) * best_ma)
            if collapsed:  # keep the last good ppo_last.pt and ppo_best.pt; do not overwrite with the collapsed policy
                reason = "collapse"
                log(f"collapse guard: kl {res['kl']:.4f} (limit {kl_limit}), ma {ma:.1f} vs best {best_ma:.1f}; keeping best")
                break
            cpu_model = {k: torch.from_numpy(v) for k, v in _cpu_state(policy).items()}  # loadable without CUDA
            _atomic_save(v6_payload(cpu_model, optimizer.state_dict(), u + 1, cfg, "expert",
                                    {**base_extra, "history": history, "best_ma": best_ma, "best_update": best_update,
                                     "rng": {"seed": seed, "next_update": u + 1, "seed0": seed0}}), last_path)
            saved = u + 1
            done = u + 1 >= updates
            _write_json(state_path, {"done": done, "update": u + 1, "reason": "max_updates" if done else "running"})
            if not done and max_minutes is not None and (time.time() - t_start) / 60 >= max_minutes:
                reason = "max_minutes"
                break
    finally:
        if pool:
            pool.terminate()
            pool.join()
    return _finish(history, best_ma, saved, reason, metrics, state_path, reason in ("max_updates", "collapse"))


def _finish(history, best_ma, updates_done, reason, metrics, state_path, done) -> dict:
    nws = [h["net_worth"] for h in history]
    m = {"updates_done": updates_done, "reason": reason, "first_return": nws[0] if nws else None,
         "last_return": nws[-1] if nws else None, "best_return": max(nws) if nws else None,
         "best_moving_average": best_ma if nws else None, "first_kl": history[0]["kl"] if history else None,
         "last_kl": history[-1]["kl"] if history else None}
    _write_json(state_path, {"done": done, "update": updates_done, "reason": reason})
    if metrics:
        _write_json(Path(metrics), {**m, "history": history})
    return m


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--strategy", required=True)
    ap.add_argument("--bc", required=True, help="BC expert checkpoint (KL anchor and starting point)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--updates", type=int, default=100)
    ap.add_argument("--samples", type=int, default=16384, help="decisions per update, over all workers")
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--minibatch", type=int, default=1024)
    ap.add_argument("--beta", type=float, default=0.1)
    ap.add_argument("--lr", type=float, default=3e-5)
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--max-minutes", type=float, default=None)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--metrics", default=None)
    ap.add_argument("--kl-limit", type=float, default=1.0)
    ap.add_argument("--value-warmup", type=int, default=2, help="initial updates that train only the value head")
    ap.add_argument("--v5", nargs="*", default=[], help="optional v5 PPO checkpoints as rivals; missing paths skipped")
    ap.add_argument("--playing-ticks", type=int, default=None)
    a = ap.parse_args(argv)
    env_kwargs = {"playing_ticks": a.playing_ticks} if a.playing_ticks else {}
    m = train(a.strategy, a.bc, a.out, a.updates, a.samples, a.epochs, a.minibatch, a.beta, a.lr, a.workers, a.seed,
              a.max_minutes, a.resume, a.metrics, kl_limit=a.kl_limit, value_warmup=a.value_warmup, v5=a.v5,
              env_kwargs=env_kwargs, log=lambda s: print(s, flush=True))
    print(json.dumps(m), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
