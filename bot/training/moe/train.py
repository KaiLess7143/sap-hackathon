"""MoE league training (openspec/changes/train-moe-league).

    python -m bot.training.moe.train --config bot/training/configs/moe/combo_a.yaml [--final] [--device cuda]
    python -m bot.training.moe.train --smoke OUT_DIR --workers 2      # tiny random experts, a few updates

Phases: `supervised` (router + encoder on playout labels, experts frozen), `router` (PPO, experts frozen),
`full` (PPO on everything, KL of each expert to its starting weights, load balancing, collapse alarm).
The GPU holds the model for gradient steps; sim workers (spawned processes) roll out episodes on CPU copies.
Checkpoints: `last.pt` + `ckpt-<update>.pt` every `ckpt_every` updates (resume restarts from `last.pt`),
`best.pt` by mean learner net worth, `snapshots/moe-<update>.pt` join the league as MoE rivals.
"""
from __future__ import annotations

import argparse
import copy
import glob
import gzip
import json
import multiprocessing as mp
import os
import random
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from torch.distributions import Categorical

from bot.training import interface
from bot.training.env_v6 import SpiceRushV6Env
from bot.training.experts.policy import ExpertPolicy, masked_logits
from bot.training.moe import league
from bot.training.moe.losses import load_balance_loss, mixture_entropy
from bot.training.moe.model import MoEPolicy
from bot.training.simulator.rules import GameRules

HEADS = list(interface.HEADS)
HI = {h: i for i, h in enumerate(HEADS)}
SIGN_HEADS = ("supplier", "markup", "quantity", "duration")  # only matter when the contract head signs
SEED_SETS = Path(league.HELD_OUT_PATH).with_name("seed_sets.yaml")

DEFAULTS = {
    "name": "combo", "out": "runs/moe", "seed": 0, "seed_base": 100_000, "device": "auto", "workers": 2,
    "experts": [], "expert_rivals": None, "rules": [], "others": [], "moes": [], "mix": None,
    "teams": 20, "playing_ticks": 100, "auction_round_ms": 10_000, "episodes_per_update": 20,
    "supervised": {"shards": None, "epochs": 5, "lr": 1e-3, "batch": 256, "max_states": 20_000},
    "router_updates": 50, "full_updates": 150, "ckpt_every": 10, "snapshot_every": 10, "max_snapshots": 8,
    "ppo": {"lr": 1e-4, "lr_expert": 1e-5, "epochs": 3, "minibatch": 512, "clip": 0.2, "gamma": 0.999, "lam": 0.95,
            "vf": 0.5, "ent": 0.01, "kl": 0.05, "lb": 0.01, "max_grad_norm": 1.0},
    "hf": {"repo": "UPBee/spicerush-moe", "dest": None},
}


def load_config(path) -> dict:
    import yaml
    cfg = json.loads(json.dumps(DEFAULTS))
    for k, v in (yaml.safe_load(Path(path).read_text()) or {}).items():
        cfg[k] = {**cfg[k], **v} if isinstance(cfg.get(k), dict) and isinstance(v, dict) else v
    return cfg


# ------------------------------------------------------------------ guards

def eval_seed_ranges(path=SEED_SETS) -> list[tuple[int, int]]:
    import yaml
    p = Path(path)
    if not p.exists():
        return []
    return [(int(v["start"]), int(v["start"]) + int(v["count"])) for v in yaml.safe_load(p.read_text()).values()]


def draw_seed(base: int, n: int, ranges) -> int:
    """n-th training game seed, skipping Jerry's selection and held-out seed ranges."""
    s = base + n
    while any(a <= s < b for a, b in ranges):
        s += 1
    return s


def check_final(cfg: dict) -> None:
    """--final needs both of evaluate-candidates' files and a real (non-smoke) run."""
    league.load_held_out(final=True)
    if not Path(SEED_SETS).exists():
        raise league.HeldOutError(f"--final needs the evaluation seed sets, but {SEED_SETS} does not exist")
    if cfg["name"].startswith("smoke"):
        raise league.HeldOutError("a smoke config cannot be a --final run")


class CollapseAlarm:
    """True once one expert holds more than `limit` mean weight in both phases for `patience` updates in a row."""

    def __init__(self, limit: float = 0.9, patience: int = 10):
        self.limit, self.patience, self.run = limit, patience, 0

    def update(self, mean_weights: dict) -> bool:
        both = len(mean_weights) == 2 and all(max(w) > self.limit for w in mean_weights.values())
        self.run = self.run + 1 if both else 0
        if self.run >= self.patience:
            self.run = 0
            return True
        return False


# ------------------------------------------------------------------ rollout (runs in a worker)

_W: dict = {}


def _init_worker() -> None:
    torch.set_num_threads(1)


def _rollout_model(pid, payload) -> MoEPolicy:
    if _W.get("pid") != pid:
        _W["model"], _W["pid"] = MoEPolicy.from_checkpoint(payload, freeze_experts=False).eval(), pid
    return _W["model"]


def _sample(model, obs, slot: int, masks: dict) -> tuple[dict, dict, float]:
    """One model call; samples every masked head from the mixture. Returns (actions, log-prob per head, value)."""
    flat, tokens = torch.tensor([obs.flat]), torch.tensor([obs.tokens])
    tmask, slot_oh = torch.tensor([obs.token_mask]), torch.zeros(1, interface.MAX_SLOTS)
    slot_oh[0, slot] = 1
    with torch.inference_mode():
        out = model(flat, slot_oh, tokens, tmask, {h: torch.tensor([m]) for h, m in masks.items()})
        acts, lps = {}, {}
        for h, lp in out["log_probs"].items():
            a = Categorical(logits=lp).sample()
            acts[h], lps[h] = int(a), float(lp[0, a])
    return acts, lps, float(out["value"][0])


def rollout(task) -> dict:
    """One episode of the learner against a sampled roster. Returns numpy arrays plus per-label rival stats."""
    pid, payload, roster, seed, pool_stats, rcfg = task
    model = _rollout_model(pid, payload)
    labels_roster = [league.label_of(s) for s in roster]
    env = SpiceRushV6Env([league.rival_factory(s) for s in roster], seed=seed, teams=rcfg["teams"],
                         playing_ticks=rcfg["playing_ticks"],
                         rules=GameRules(auction_round_duration_ms=rcfg["auction_round_ms"]))
    team_label, mem_rng, pool = {}, random.Random(seed), league.StylePool(copy.deepcopy(pool_stats))

    def memory_fn(seat, rivals):
        team_label.update({t: labels_roster[i % len(roster)] for i, t in enumerate(rivals)})
        return pool.memory(team_label, mem_rng)
    env.memory_fn = memory_fn

    rows = []  # one dict per learner decision
    obs, info = env.reset(seed)
    while True:
        if info["phase"] == "AUCTION":
            acts, lps, value = _sample(model, obs, 0, {"store": info["masks"]["store"]})
            bmask = info["bid_mask"](acts["store"])
            a2, lp2, _ = _sample(model, obs, 0, {"bid": bmask})
            acts.update(a2)
            lps.update(lp2)
            masks, present, slot = {"store": info["masks"]["store"], "bid": bmask}, {"store", "bid"}, -1
        else:
            masks, slot = info["masks"], info["slot"]
            acts, lps, value = _sample(model, obs, slot, masks)
            present = {"price", "contract"} | (set(SIGN_HEADS) if acts["contract"] == interface.CONTRACT_SIGN else set())
        rows.append({"obs": obs, "slot": slot, "masks": masks, "present": present, "acts": acts,
                     "logp": sum(lps[h] for h in present), "value": value, "auction": slot < 0})
        obs, reward, done, info = env.step(acts)
        rows[-1]["reward"], rows[-1]["done"] = reward, done
        if done:
            break
    rm = interface.RivalMemory()
    rm.record_game(env.engine, team_label)
    return {"data": _pack(rows), "stats": rm.stats, "net_worth": info["net_worth"], "seed": seed,
            "classification": info["classification"], "n": len(rows)}


def _pack(rows: list[dict]) -> dict:
    n, f32 = len(rows), np.float32
    masks = {h: np.ones((n, k), dtype=bool) for h, k in interface.HEADS.items()}
    present, acts = np.zeros((n, len(HEADS)), dtype=bool), np.zeros((n, len(HEADS)), dtype=np.int64)
    slot = np.zeros((n, interface.MAX_SLOTS), dtype=f32)
    for i, r in enumerate(rows):
        for h, m in r["masks"].items():
            masks[h][i] = m
        for h in r["present"]:
            present[i, HI[h]], acts[i, HI[h]] = True, r["acts"][h]
        if r["slot"] >= 0:
            slot[i, r["slot"]] = 1
    return {"flat": np.asarray([r["obs"].flat for r in rows], f32), "tokens": np.asarray([r["obs"].tokens for r in rows], f32),
            "tmask": np.asarray([r["obs"].token_mask for r in rows], bool), "slot": slot,
            "masks": masks, "present": present, "acts": acts, "logp": np.asarray([r["logp"] for r in rows], f32),
            "value": np.asarray([r["value"] for r in rows], f32), "reward": np.asarray([r["reward"] for r in rows], f32),
            "auction": np.asarray([r["auction"] for r in rows], bool)}


# ------------------------------------------------------------------ PPO

def gae(reward, value, gamma: float, lam: float):
    """One finished episode (terminal value 0). Returns (advantage, return)."""
    n, adv, last = len(reward), np.zeros(len(reward), np.float32), 0.0
    for t in reversed(range(n)):
        nv = value[t + 1] if t + 1 < n else 0.0
        last = reward[t] + gamma * nv - value[t] + gamma * lam * last
        adv[t] = last
    return adv, adv + value


def merge(episodes: list[dict], gamma: float, lam: float) -> dict:
    parts = []
    for ep in episodes:
        d = ep["data"]
        adv, ret = gae(d["reward"], d["value"], gamma, lam)
        parts.append({**d, "adv": adv, "ret": ret})
    out = {}
    for k in parts[0]:
        out[k] = ({h: np.concatenate([p[k][h] for p in parts]) for h in parts[0][k]} if k == "masks"
                  else np.concatenate([p[k] for p in parts]))
    for grp in (out["auction"], ~out["auction"]):  # advantage normalised per phase
        if grp.sum() > 1:
            a = out["adv"][grp]
            out["adv"][grp] = (a - a.mean()) / (a.std() + 1e-8)
    return out


def _tensors(batch: dict, idx, device) -> dict:
    t = {k: torch.as_tensor(batch[k][idx]).to(device) for k in
         ("flat", "tokens", "tmask", "slot", "present", "acts", "logp", "adv", "ret", "auction")}
    t["masks"] = {h: torch.as_tensor(m[idx]).to(device) for h, m in batch["masks"].items()}
    return t


def expert_kl(model: MoEPolicy, ref, t: dict) -> torch.Tensor:
    """Mean over experts of KL(start || now), summed over present heads; masked choices contribute nothing."""
    total = 0.0
    for cur, r in zip(model.experts, ref):
        o = cur(t["flat"], t["slot"])
        with torch.no_grad():
            ro = r(t["flat"], t["slot"])
        for h in HEADS:
            lp = F.log_softmax(masked_logits(o[h], t["masks"][h]), -1)
            lr = F.log_softmax(masked_logits(ro[h], t["masks"][h]), -1)
            total = total + (t["present"][:, HI[h]] * (lr.exp() * (lr - lp)).sum(-1)).mean()
    return total / len(ref)


def ppo_update(model, opt, batch: dict, p: dict, lb_coef: float, device, ref=None) -> dict:
    n = len(batch["logp"])
    stats, wsum, wn, steps = {"loss": 0.0, "kl": 0.0, "ent": 0.0, "clipfrac": 0.0}, {}, {}, 0
    model.train()
    for epoch in range(p["epochs"]):
        perm = np.random.permutation(n)
        for s in range(0, n, p["minibatch"]):
            t = _tensors(batch, perm[s:s + p["minibatch"]], device)
            out = model(t["flat"], t["slot"], t["tokens"], t["tmask"], t["masks"])
            lp, pres = out["log_probs"], t["present"].float()
            new = sum(pres[:, HI[h]] * lp[h].gather(1, t["acts"][:, HI[h]:HI[h] + 1]).squeeze(1) for h in HEADS)
            ratio = (new - t["logp"]).exp()
            pg = -torch.min(ratio * t["adv"], ratio.clamp(1 - p["clip"], 1 + p["clip"]) * t["adv"]).mean()
            ent = sum(pres[:, HI[h]] * mixture_entropy(lp[h]) for h in HEADS).mean()
            loss = (pg + p["vf"] * F.mse_loss(out["value"], t["ret"]) - p["ent"] * ent
                    + lb_coef * load_balance_loss(out["weights"]))
            kl = torch.zeros((), device=device)
            if ref is not None and p["kl"] > 0:
                kl = expert_kl(model, ref, t)
                loss = loss + p["kl"] * kl
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_([q for g in opt.param_groups for q in g["params"]], p["max_grad_norm"])
            opt.step()
            for k, v in (("loss", loss), ("kl", kl), ("ent", ent),
                         ("clipfrac", ((ratio - 1).abs() > p["clip"]).float().mean())):
                stats[k] += float(v)
            steps += 1
            if epoch == 0:  # router weights as the policy sees them, per phase (collapse alarm)
                w, aucs = out["weights"].detach().cpu(), t["auction"].cpu()
                for key, sel in (("auction", aucs), ("playing", ~aucs)):
                    if sel.any():
                        wsum[key], wn[key] = wsum.get(key, 0) + w[sel].sum(0), wn.get(key, 0) + int(sel.sum())
    stats = {m: v / max(1, steps) for m, v in stats.items()}
    stats["router_weights"] = {key: (wsum[key] / wn[key]).tolist() for key in wsum}
    return stats


# ------------------------------------------------------------------ phase 1: supervised router

def load_router_labels(shards: str, names: list[str], max_states: int, seed: int = 0) -> list:
    """(game seed, tokens, token_mask, label) from playout shards; label = best expert by (qualified, net worth)."""
    rows = []
    for f in sorted(glob.glob(os.path.join(shards, "*.jsonl.gz"))):
        with gzip.open(f, "rt") as fh:
            for line in fh:
                d = json.loads(line)
                idx = {league.spec_name(s): k for k, s in enumerate(d["experts"])}
                missing = [n for n in names if n not in idx]
                if missing:
                    raise ValueError(f"{f}: playout experts {sorted(idx)} lack MoE experts {missing}")
                order = [idx[n] for n in names]
                best = max(range(len(names)), key=lambda k: (d["qualified"][order[k]], d["net_worths"][order[k]]))
                rows.append((d["seed"], d["tokens"], d["token_mask"], best))
    return random.Random(seed).sample(rows, max_states) if len(rows) > max_states else rows


def supervised_router(model: MoEPolicy, rows: list, p: dict, device, log=print) -> dict:
    """Cross entropy on encoder + router (experts frozen); holdout = games with seed % 5 == 0."""
    train = [r for r in rows if r[0] % 5 != 0] or rows
    hold = [r for r in rows if r[0] % 5 == 0] or train

    def tens(rs):
        return (torch.tensor([r[1] for r in rs], dtype=torch.float32), torch.tensor([r[2] for r in rs], dtype=torch.bool),
                torch.tensor([r[3] for r in rs]))
    (xt, mt, yt), (xh, mh, yh) = tens(train), tens(hold)
    model.freeze_experts()
    opt = torch.optim.AdamW(list(model.encoder.parameters()) + list(model.router.parameters()), lr=p["lr"])
    model.to(device).train()
    for _ in range(p["epochs"]):
        perm = torch.randperm(len(yt))
        for s in range(0, len(perm), p["batch"]):
            i = perm[s:s + p["batch"]]
            logits, _ = model.router(model.encoder(xt[i].to(device), mt[i].to(device))[0])
            loss = F.cross_entropy(logits, yt[i].to(device))
            opt.zero_grad()
            loss.backward()
            opt.step()
    model.eval()
    with torch.no_grad():
        pred = torch.cat([model.router(model.encoder(xh[s:s + 512].to(device), mh[s:s + 512].to(device))[0])[0]
                          .argmax(-1).cpu() for s in range(0, len(yh), 512)])
    const = int(torch.bincount(yt, minlength=len(model.names)).argmax())
    res = {"holdout_acc": float((pred == yh).float().mean()), "constant_acc": float((yh == const).float().mean()),
           "states": len(rows), "holdout_states": len(yh)}
    log(f"supervised router: {res}")
    return res


# ------------------------------------------------------------------ main loop

def make_optimizer(model: MoEPolicy, phase: str, p: dict):
    rest = [q for n, q in model.named_parameters() if not n.startswith("experts.") and q.requires_grad]
    groups = [{"params": rest, "lr": p["lr"]}]
    if phase == "full":
        groups.append({"params": list(model.experts.parameters()), "lr": p["lr_expert"]})
    return torch.optim.Adam(groups)


def save_checkpoint(path, model, opt, cfg, state) -> None:
    payload = model.to_payload(opt.state_dict() if opt else None, state["update"], cfg, extra={"train": state})
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    tmp = f"{path}.tmp"
    torch.save(payload, tmp)
    os.replace(tmp, path)


def run(cfg: dict, final: bool = False, resume: bool = True, log=print) -> dict:
    held_out = league.load_held_out(final=final)
    if final:
        check_final(cfg)
    ranges = eval_seed_ranges()
    out = Path(cfg["out"])
    out.mkdir(parents=True, exist_ok=True)
    device = torch.device(("cuda" if torch.cuda.is_available() else "cpu") if cfg["device"] == "auto" else cfg["device"])
    expert_specs = [f"expert:{e}" for e in cfg["experts"]]
    sampler = league.LeagueSampler(cfg["rules"], expert_specs if cfg["expert_rivals"] is None else cfg["expert_rivals"],
                                   cfg["others"], cfg["moes"], cfg["mix"], held_out, cfg["max_snapshots"], cfg["seed"])
    torch.manual_seed(cfg["seed"])
    np.random.seed(cfg["seed"])
    names = [league.spec_name(s) for s in expert_specs]
    model = MoEPolicy([ExpertPolicy.from_checkpoint(e) for e in cfg["experts"]], names, freeze_experts=True)
    state = {"update": 0, "phase": "supervised", "phase_update": 0, "episodes": 0, "lb_coef": cfg["ppo"]["lb"],
             "best": float("-inf"), "snapshots": [], "pool": {}, "alarm_run": 0}
    saved_opt, last = None, out / "last.pt"
    if resume and last.exists():
        ck = torch.load(last, map_location="cpu")
        model.load_state_dict(ck["model"])
        state, saved_opt = {**state, **ck["extra"]["train"]}, ck["optimizer"]
        if state["phase"] == "done":  # a larger full_updates reopens the full phase from the saved count
            state["phase"] = "full"
        for s in state["snapshots"]:
            sampler.add_snapshot(s)
        log(f"resumed {last} at update {state['update']} (phase {state['phase']})")
    pool, alarm = league.StylePool(state["pool"]), CollapseAlarm()
    alarm.run = state["alarm_run"]

    sup = cfg["supervised"]
    if state["phase"] == "supervised":
        if sup["shards"]:
            rows = load_router_labels(sup["shards"], names, sup["max_states"], cfg["seed"])
            state["supervised"] = supervised_router(model, rows, sup, device, log)
        else:
            log("no playout shards configured: skipping the supervised phase")
        state["phase"], state["phase_update"] = "router", 0
        save_checkpoint(last, model.cpu(), None, cfg, state)

    procs = mp.get_context("spawn").Pool(cfg["workers"], initializer=_init_worker) if cfg["workers"] > 0 else None
    rcfg = {k: cfg[k] for k in ("teams", "playing_ticks", "auction_round_ms")}
    metrics, p = open(out / "metrics.jsonl", "a"), cfg["ppo"]
    ref = opt = opt_phase = None
    try:
        while state["phase"] != "done":
            phase = state["phase"]
            total = cfg["router_updates"] if phase == "router" else cfg["full_updates"]
            if state["phase_update"] >= total:
                state["phase"], state["phase_update"] = ("full", 0) if phase == "router" else ("done", state["phase_update"])
                continue
            if opt_phase != phase:
                (model.unfreeze_experts() if phase == "full" else model.freeze_experts())
                model.to(device)
                opt, opt_phase = make_optimizer(model, phase, p), phase
                if saved_opt is not None and state["phase_update"] > 0:
                    opt.load_state_dict(saved_opt)
                saved_opt = None
                # KL anchor = the experts as loaded from their own checkpoints, also after a resume
                ref = ([ExpertPolicy.from_checkpoint(e).to(device).eval().requires_grad_(False) for e in cfg["experts"]]
                       if phase == "full" else None)
            t0, pid = time.time(), f"{os.getpid()}-{time.time_ns()}"
            payload = copy.deepcopy(model).cpu().to_payload()
            tasks = []
            for _ in range(cfg["episodes_per_update"]):
                seed = draw_seed(cfg["seed_base"], state["episodes"], ranges)
                state["episodes"] += 1
                tasks.append((pid, payload, sampler.sample(cfg["teams"] - 1), seed, pool.stats, rcfg))
            eps = procs.map(rollout, tasks, chunksize=1) if procs else [rollout(t) for t in tasks]
            for ep in eps:
                pool.merge(ep["stats"])
            batch = merge(eps, p["gamma"], p["lam"])
            stats = ppo_update(model, opt, batch, p, state["lb_coef"], device, ref)
            state["update"] += 1
            state["phase_update"] += 1
            nw = float(np.mean([e["net_worth"] for e in eps]))
            if alarm.update(stats["router_weights"]):
                state["lb_coef"] *= 2
                log(f"WARNING: router collapse (one expert > 90% weight in both phases for 10 updates); "
                    f"load-balancing coefficient doubled to {state['lb_coef']}")
            state["alarm_run"], state["pool"] = alarm.run, pool.stats
            rec = {"update": state["update"], "phase": phase, "net_worth": nw, "decisions": len(batch["logp"]),
                   "qualified": float(np.mean([e["classification"] is None for e in eps])), "lb_coef": state["lb_coef"],
                   "secs": round(time.time() - t0, 1), **stats}
            metrics.write(json.dumps(rec) + "\n")
            metrics.flush()
            weights = {k: [round(x, 2) for x in v] for k, v in stats["router_weights"].items()}
            log(f"[{phase} {state['phase_update']}/{total}] nw={nw:.0f} loss={stats['loss']:.3f} "
                f"kl={stats['kl']:.4f} weights={weights} {rec['secs']}s")
            cpu = copy.deepcopy(model).cpu()
            if nw > state["best"]:
                state["best"] = nw
                save_checkpoint(out / "best.pt", cpu, None, cfg, state)
            if state["update"] % cfg["snapshot_every"] == 0:
                snap = str(out / "snapshots" / f"moe-{state['update']}.pt")
                save_checkpoint(snap, cpu, None, cfg, state)
                sampler.add_snapshot(f"moe:{snap}")
                state["snapshots"] = sampler.snapshots[:]
            if state["update"] % cfg["ckpt_every"] == 0 or state["phase_update"] >= total:
                save_checkpoint(out / f"ckpt-{state['update']}.pt", cpu, opt, cfg, state)
                save_checkpoint(last, cpu, opt, cfg, state)
    finally:
        metrics.close()
        if procs:
            procs.terminate()
    save_checkpoint(last, copy.deepcopy(model).cpu(), opt, cfg, state)
    return state


# ------------------------------------------------------------------ HF upload (run on the VM)

def upload_hf(cfg: dict, log=print) -> None:
    """Uploads best.pt, last.pt and metrics to HF `moe/<name>/`. Needs HF_TOKEN. best.pt is chosen by training net
    worth, a stand-in until evaluate-candidates ranks the checkpoints."""
    from huggingface_hub import HfApi
    token = os.environ.get("HF_TOKEN")
    if not token:
        raise SystemExit("--upload needs HF_TOKEN in the environment")
    out, dest = Path(cfg["out"]), cfg["hf"]["dest"] or f"moe/{cfg['name']}"
    (out / "MODEL_CARD.md").write_text(
        f"# {cfg['name']}\nMoE over experts {', '.join(Path(e).stem for e in cfg['experts'])}, trained by "
        f"`bot.training.moe.train` (league PPO). best.pt = best mean training net worth; the final ranking comes "
        f"from evaluate-candidates.\n")
    api = HfApi(token=token)
    for f in ("best.pt", "last.pt", "metrics.jsonl", "MODEL_CARD.md"):
        if (out / f).exists():
            api.upload_file(path_or_fileobj=str(out / f), path_in_repo=f"{dest}/{f}", repo_id=cfg["hf"]["repo"])
            log(f"uploaded {dest}/{f}")


# ------------------------------------------------------------------ smoke

def make_smoke(out: str, workers: int = 2) -> dict:
    """Three tiny random experts, synthetic playout shards and a 2+2 update config."""
    from bot.training.simulator.engine import Engine
    from bot.training.simulator.map_loader import load_map
    root = Path(out)
    (root / "experts").mkdir(parents=True, exist_ok=True)
    (root / "shards").mkdir(exist_ok=True)
    paths = []
    for i, n in enumerate("abc"):
        torch.manual_seed(i)
        paths.append(str(root / "experts" / f"{n}.pt"))
        torch.save(ExpertPolicy(16).to_payload(strategy=n), paths[-1])
    rng, rows = random.Random(0), []
    for seed in range(10):
        e = Engine(load_map(), list(range(20)), starting_balance=100000, playing_ticks=6, rng=random.Random(seed),
                   rules=GameRules(auction_round_duration_ms=10000))
        o = interface.encode(e, 0)
        rows.append({"seed": seed, "experts": [f"expert:{p}" for p in paths], "tokens": o.tokens,
                     "token_mask": o.token_mask, "net_worths": [rng.randint(0, 9) for _ in paths],
                     "qualified": [True] * len(paths)})
    with gzip.open(root / "shards" / "shard-00000.jsonl.gz", "wt") as f:
        f.write("\n".join(json.dumps(r) for r in rows) + "\n")
    cfg = json.loads(json.dumps(DEFAULTS))
    cfg.update({"name": "smoke", "out": str(root / "run"), "experts": paths, "rules": ["rule:strong", "rule:adaptive"],
                "workers": workers, "playing_ticks": 6, "episodes_per_update": 2, "router_updates": 2,
                "full_updates": 2, "ckpt_every": 1, "snapshot_every": 1})
    cfg["supervised"].update({"shards": str(root / "shards"), "epochs": 2, "batch": 4})
    cfg["ppo"].update({"epochs": 1, "minibatch": 128})
    return cfg


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config")
    ap.add_argument("--smoke", metavar="DIR")
    ap.add_argument("--final", action="store_true", help="refuse to start without the held-out styles and seed files")
    ap.add_argument("--device")
    ap.add_argument("--workers", type=int)
    ap.add_argument("--no-resume", action="store_true")
    ap.add_argument("--upload", action="store_true")
    a = ap.parse_args(argv)
    if not (a.config or a.smoke):
        ap.error("need --config or --smoke")
    cfg = make_smoke(a.smoke, a.workers if a.workers is not None else 2) if a.smoke else load_config(a.config)
    for k in ("device", "workers"):
        if getattr(a, k) is not None:
            cfg[k] = getattr(a, k)
    run(cfg, final=a.final, resume=not a.no_resume)
    if a.upload:
        upload_hf(cfg)


if __name__ == "__main__":
    main()
