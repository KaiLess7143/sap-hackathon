"""Behavior cloning of a teacher from datagen shards (train-strategy-experts task 2.2, 2.4).

    python3 -m bot.training.experts.bc --teacher X --data DIR --out CKPT.pt [--epochs 10 --batch 1024 --lr 1e-3
        --holdout 0.1 --hidden 256 --seed 0 --metrics JSON]

Masked cross-entropy on every head, only on rows where the teacher chose that head (action != -1) and the
action is legal under the mask. Whole games (seed, game) are held out for validation; flat_mean/std come from
the training rows only. The value head is not trained here.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import torch
import torch.nn.functional as F

from ..interface import HEADS
from .policy import ExpertPolicy

CONV_ERROR_WARN = 0.05


def load_shards(data) -> dict:
    paths = sorted(Path(data).glob("shard_*.pt"))
    if not paths:
        raise FileNotFoundError(f"no shard_*.pt in {data} (convert .json.gz with datagen.json_to_pt)")
    shards = [s for s in (torch.load(p, map_location="cpu") for p in paths) if len(s["phase"])]
    if not shards:
        raise ValueError(f"all shards in {data} are empty")
    teachers = {s["teacher"] for s in shards}
    if len(teachers) != 1:
        raise ValueError(f"shards mix teachers: {sorted(teachers)}")
    cat = lambda key: torch.cat([s[key] for s in shards])  # noqa: E731
    return {"teacher": teachers.pop(), "flat": cat("flat"), "slot": cat("slot"), "error": cat("error"),
            "seed": cat("seed"), "game": cat("game"),
            "masks": {h: torch.cat([s["masks"][h] for s in shards]) for h in HEADS},
            "actions": {h: torch.cat([s["actions"][h] for s in shards]) for h in HEADS}}


def split_games(seed: torch.Tensor, game: torch.Tensor, holdout: float, rng_seed: int):
    """Boolean train/val row masks; whole games are held out (at least one when there are 2+ games)."""
    key = seed * (1 << 20) + game
    games = torch.unique(key)
    n_val = min(len(games) - 1, max(1, round(holdout * len(games)))) if holdout > 0 and len(games) > 1 else 0
    perm = torch.randperm(len(games), generator=torch.Generator().manual_seed(rng_seed))
    val = torch.isin(key, games[perm[:n_val]])
    return ~val, val


def head_terms(out, masks, actions):
    """{head: (summed CE, n correct, n rows)} over rows where the head was used with a legal action."""
    terms = {}
    for h in HEADS:
        a = actions[h]
        ok = (a >= 0) & masks[h].gather(1, a.clamp(min=0)[:, None])[:, 0]
        if not ok.any():
            continue
        logits = ExpertPolicy.masked_logits(out[h][ok], masks[h][ok])
        ce = F.cross_entropy(logits, a[ok], reduction="sum")
        terms[h] = (ce, (logits.argmax(-1) == a[ok]).sum().item(), int(ok.sum()))
    return terms


def _batch(d, idx, device):
    return (d["flat"][idx].to(device), d["slot"][idx].to(device),
            {h: m[idx].to(device) for h, m in d["masks"].items()},
            {h: a[idx].to(device) for h, a in d["actions"].items()})


@torch.no_grad()
def evaluate(model, d, rows: torch.Tensor, device, batch: int) -> dict:
    model.eval()
    ce, hit, cnt = {h: 0.0 for h in HEADS}, {h: 0 for h in HEADS}, {h: 0 for h in HEADS}
    for i in range(0, len(rows), batch):
        flat, slot, masks, actions = _batch(d, rows[i:i + batch], device)
        for h, (c, k, n) in head_terms(model(flat, slot), masks, actions).items():
            ce[h] += c.item()
            hit[h] += k
            cnt[h] += n
    used = [h for h in HEADS if cnt[h]]
    return {"loss": sum(ce[h] / cnt[h] for h in used) if used else None,
            "accuracy": {h: hit[h] / cnt[h] for h in used}, "samples": {h: cnt[h] for h in used}}


def train_bc(teacher: str, data, out, epochs: int = 10, batch: int = 1024, lr: float = 1e-3, holdout: float = 0.1,
             hidden: int = 256, seed: int = 0, metrics=None) -> dict:
    d = load_shards(data)
    if d["teacher"] != teacher:
        raise ValueError(f"shards are from teacher {d['teacher']!r}, not {teacher!r}")
    torch.manual_seed(seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    train_mask, val_mask = split_games(d["seed"], d["game"], holdout, seed)
    train_rows, val_rows = train_mask.nonzero()[:, 0], val_mask.nonzero()[:, 0]
    conv = d["error"].mean().item()
    if conv > CONV_ERROR_WARN:
        print(f"WARNING: teacher {teacher} mean conversion error {conv:.3f} > {CONV_ERROR_WARN}; "
              "the expert will be a worse copy")

    model = ExpertPolicy(hidden)
    model.set_normalisation(*ExpertPolicy.compute_normalisation(d["flat"][train_rows]))
    model.to(device)
    opt = torch.optim.Adam(model.parameters(), lr=lr)
    gen = torch.Generator().manual_seed(seed)
    history = []
    for epoch in range(epochs):
        model.train()
        perm = train_rows[torch.randperm(len(train_rows), generator=gen)]
        total, batches = 0.0, 0
        for i in range(0, len(perm), batch):
            flat, slot, masks, actions = _batch(d, perm[i:i + batch], device)
            terms = head_terms(model(flat, slot), masks, actions)
            if not terms:
                continue
            loss = sum(c / n for c, _, n in terms.values())  # each head weighs the same
            opt.zero_grad()
            loss.backward()
            opt.step()
            total += loss.item()
            batches += 1
        history.append(total / max(batches, 1))
        print(f"epoch {epoch + 1}/{epochs} train_loss {history[-1]:.4f}", flush=True)

    train_eval = evaluate(model, d, train_rows, device, batch)
    val_eval = evaluate(model, d, val_rows, device, batch) if len(val_rows) else {"loss": None, "accuracy": {}, "samples": {}}
    games = lambda m: len(torch.unique((d["seed"] * (1 << 20) + d["game"])[m]))  # noqa: E731
    result = {"teacher": teacher, "epochs": epochs, "device": str(device),
              "train_loss": train_eval["loss"], "train_loss_history": history, "val_loss": val_eval["loss"],
              "heldout_accuracy": val_eval["accuracy"], "train_accuracy": train_eval["accuracy"],
              "samples": {"rows": len(d["error"]), "train": len(train_rows),
                          "val": len(val_rows), "train_games": games(train_mask), "val_games": games(val_mask),
                          "train_per_head": train_eval["samples"], "val_per_head": val_eval["samples"]},
              "teacher_conversion_error_mean": conv}
    seeds = sorted(set(d["seed"].tolist()))
    model.cpu()
    payload = model.to_payload(update=epochs, strategy=teacher,
                               config={"epochs": epochs, "batch": batch, "lr": lr, "holdout": holdout,
                                       "hidden": hidden, "seed": seed},
                               extra={"data_seeds": seeds, "n_samples": result["samples"], "metrics": result})
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    torch.save(payload, out)
    mpath = Path(metrics) if metrics else Path(str(out) + ".metrics.json")
    mpath.write_text(json.dumps(result, indent=1))
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--teacher", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--epochs", type=int, default=10)
    ap.add_argument("--batch", type=int, default=1024)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--holdout", type=float, default=0.1)
    ap.add_argument("--hidden", type=int, default=256)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--metrics", default=None)
    a = ap.parse_args()
    r = train_bc(a.teacher, a.data, a.out, a.epochs, a.batch, a.lr, a.holdout, a.hidden, a.seed, a.metrics)
    print(json.dumps({k: r[k] for k in ("train_loss", "val_loss", "heldout_accuracy", "teacher_conversion_error_mean")}))


if __name__ == "__main__":
    main()
