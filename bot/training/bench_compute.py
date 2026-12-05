"""R2 benchmark: hardware, sim throughput vs workers, BC / MoE / PPO-style step speed (openspec/COMPUTE.md).

    python -m bot.training.bench_compute [--out FILE] [--budget 20] [--limit 540]

Prints one JSON object. Sim runs first (before torch is imported) so per-worker RSS is not inflated.
Training numbers use synthetic data of the real shapes: they measure the model step, not the data.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import resource
import subprocess
import time
from multiprocessing import Pool

T0 = time.time()
LIMIT = 540.0


def left() -> float:
    return LIMIT - (time.time() - T0)


def hw() -> dict:
    mem = {k: int(v.split()[0]) // 1024 for k, v in
           (l.split(":", 1) for l in open("/proc/meminfo")) if k in ("MemTotal", "MemAvailable")}
    gpu = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                         capture_output=True, text=True).stdout.strip()
    return {"gpu": gpu or None, "vcpus": len(os.sched_getaffinity(0)), "ram_mb": mem["MemTotal"],
            "ram_avail_mb": mem["MemAvailable"]}


# ------------------------------------------------------------------ sim
def _specs(seed):
    from .tournament.common import BACKGROUND_STYLES
    return [f"rule:{BACKGROUND_STYLES[(i + seed) % len(BACKGROUND_STYLES)]}" for i in range(20)]


def _tournament_game(seed):
    from .tournament.common import Game
    Game(seed, _specs(seed)).run()
    return 1, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024


def _datagen_game(seed):
    from .experts.datagen import play_game
    n = len(play_game("multi_supplier", seed, seed))
    return n, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024


def worker_levels(n: int) -> list[int]:
    out = [1]
    while out[-1] * 2 < n:
        out.append(out[-1] * 2)
    return out + ([n] if n > 1 else [])


def sim_scaling(fn, unit: str, budget: float) -> list[dict]:
    rows, k, t1 = [], 2, None
    for w in worker_levels(len(os.sched_getaffinity(0))):
        if left() < 2 * budget:
            rows.append({"workers": w, "skipped": "time limit"})
            continue
        n = w * k
        t = time.time()
        with Pool(w) as pool:
            res = pool.map(fn, range(1000, 1000 + n), chunksize=1)
        wall = time.time() - t
        if t1 is None:  # first level (1 worker, 2 games) sets how many games per worker fit the budget
            t1 = wall / n
            k = max(1, min(200, int(budget / t1)))
        row = {"workers": w, "games": n, "wall_s": round(wall, 1), "games_per_s": round(n / wall, 3)}
        if unit != "games":
            row[f"{unit}_per_s"] = round(sum(r[0] for r in res) / wall, 1)
        rows.append({**row, "peak_rss_mb_per_worker": max(r[1] for r in res)})
    return rows


# ------------------------------------------------------------------ models
def _sync(torch):
    if torch.cuda.is_available():
        torch.cuda.synchronize()


def timed(torch, step, bs: int, warm: int = 5, iters: int = 30) -> dict:
    for _ in range(warm):
        step()
    _sync(torch)
    t = time.time()
    for _ in range(iters):
        step()
    _sync(torch)
    dt = time.time() - t
    return {"batch": bs, "samples_per_s": round(bs * iters / dt), "step_ms": round(1000 * dt / iters, 2)}


def bench_models() -> dict:
    import torch
    import torch.nn.functional as F
    from . import interface
    from .experts.policy import ExpertPolicy
    from .moe.model import MoEPolicy
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    H = interface.HEADS
    out = {"device": dev, "torch": torch.__version__, "bc": [], "moe_k8": [], "ppo_update": None}

    def batch(b):
        flat, slot = torch.randn(b, interface.FLAT_DIM, device=dev), torch.zeros(b, 2, device=dev)
        acts = {h: torch.randint(0, n, (b,), device=dev) for h, n in H.items()}
        masks = {h: torch.ones(b, n, dtype=torch.bool, device=dev) for h, n in H.items()}
        return flat, slot, acts, masks

    def reset_peak():
        if dev == "cuda":
            torch.cuda.reset_peak_memory_stats()

    def peak():
        return round(torch.cuda.max_memory_allocated() / 2 ** 20) if dev == "cuda" else None

    for bs in (256, 1024):  # BC: masked CE over every head + value regression
        if left() < 60:
            break
        m = ExpertPolicy().to(dev)
        opt = torch.optim.Adam(m.parameters(), 3e-4)
        flat, slot, acts, masks = batch(bs)

        def step():
            o = m(flat, slot)
            loss = sum(F.cross_entropy(ExpertPolicy.masked_logits(o[h], masks[h]), acts[h]) for h in H)
            loss = loss + F.mse_loss(o["value"], torch.zeros_like(o["value"]))
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
        reset_peak()
        out["bc"].append({**timed(torch, step, bs), "gpu_peak_mb": peak()})

    for bs in (256, 1024):  # MoE, K=8, experts unfrozen (worst case), NLL of the mixture per head
        if left() < 60:
            break
        m = MoEPolicy([ExpertPolicy() for _ in range(8)], [f"e{i}" for i in range(8)], freeze_experts=False).to(dev)
        opt = torch.optim.Adam([p for p in m.parameters() if p.requires_grad], 3e-4)
        flat, slot, acts, masks = batch(bs)
        tok = torch.randn(bs, sum(interface.TOKEN_COUNTS.values()), interface.TOKEN_DIM, device=dev)
        tmask = torch.ones(tok.shape[:2], dtype=torch.bool, device=dev)

        def step():
            o = m(flat, slot, tok, tmask, masks)
            loss = -sum(o["log_probs"][h].gather(1, acts[h].unsqueeze(1)).mean() for h in H) + o["value"].pow(2).mean()
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
        reset_peak()
        out["moe_k8"].append({**timed(torch, step, bs, iters=15), "gpu_peak_mb": peak()})

    if left() > 30:  # PPO-style update: 16384 samples, 4 epochs, minibatch 1024 (synthetic)
        m = ExpertPolicy().to(dev)
        opt = torch.optim.Adam(m.parameters(), 3e-4)
        n, mb, epochs = 16384, 1024, 4
        flat, slot, acts, masks = batch(n)
        with torch.no_grad():
            o = m(flat, slot)
            old = sum(ExpertPolicy.head_distribution(o[h], masks[h]).log_prob(acts[h]) for h in H)
        adv = torch.randn(n, device=dev)

        def update():
            for _ in range(epochs):
                for idx in torch.randperm(n, device=dev).split(mb):
                    o = m(flat[idx], slot[idx])
                    new = sum(ExpertPolicy.head_distribution(o[h], masks[h][idx]).log_prob(acts[h][idx]) for h in H)
                    r = (new - old[idx]).exp()
                    loss = -torch.min(r * adv[idx], r.clamp(0.8, 1.2) * adv[idx]).mean() + 0.5 * o["value"].pow(2).mean()
                    opt.zero_grad(set_to_none=True)
                    loss.backward()
                    opt.step()
        update()
        _sync(torch)
        t = time.time()
        update()
        _sync(torch)
        out["ppo_update"] = {"samples": n, "epochs": epochs, "minibatch": mb, "seconds": round(time.time() - t, 2)}
    return out


def main() -> None:
    global LIMIT
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--budget", type=float, default=20, help="target seconds per worker level")
    ap.add_argument("--limit", type=float, default=540, help="total seconds; later parts are skipped past it")
    a = ap.parse_args()
    LIMIT = a.limit
    res = {"hw": hw()}
    res["tournament_games"] = sim_scaling(_tournament_game, "games", a.budget)  # 20 teams, 100 playing ticks
    res["datagen"] = sim_scaling(_datagen_game, "decisions", a.budget)  # 2 teacher seats per game
    res["models"] = bench_models()
    res["total_s"] = round(time.time() - T0)
    s = json.dumps(res, indent=1)
    print(s)
    if a.out:
        os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
        open(a.out, "w").write(s)


if __name__ == "__main__":
    main()
