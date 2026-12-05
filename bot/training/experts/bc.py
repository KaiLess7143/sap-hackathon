"""Behavior cloning of a teacher from datagen shards (train-strategy-experts task 2.2, 2.4).

    python3 -m bot.training.experts.bc --teacher X --data DIR --out CKPT.pt [--epochs 30 --patience 4 --weight-decay 1e-2 --dropout 0 --ordinal-smooth 0 --cosine --batch 1024 --lr 1e-3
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

from ..interface import CONTRACT_SIGN, HEADS
from .policy import ExpertPolicy

CONTRACT_PARAMS = ("supplier", "markup", "quantity", "duration")  # only meaningful when contract == SIGN

CONV_ERROR_WARN = 0.05
ORDINAL = {"price": 32, "markup": 6, "quantity": 16, "duration": 5}  # head -> number of ordered levels (price excludes the shield)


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
    actions = {h: torch.cat([s["actions"][h] for s in shards]) for h in HEADS}
    return {"teacher": teachers.pop(), "flat": cat("flat"), "slot": cat("slot"), "error": cat("error"),
            "seed": cat("seed"), "game": cat("game"),
            "masks": {h: torch.cat([s["masks"][h] for s in shards]) for h in HEADS},
            "actions": ignore_unused_contract_labels(actions)}


def ignore_unused_contract_labels(actions: dict) -> dict:
    """capture_playing fills supplier/markup/quantity/duration with 0 when the teacher did not sign; those are
    placeholders, not choices. Without this the heads learn 'quantity 1/16, supplier 0' from the non-sign majority."""
    sign = actions["contract"] == CONTRACT_SIGN
    return {h: (torch.where(sign, a, torch.full_like(a, -1)) if h in CONTRACT_PARAMS else a)
            for h, a in actions.items()}


def split_games(seed: torch.Tensor, game: torch.Tensor, holdout: float, rng_seed: int):
    """Boolean train/val row masks; whole games are held out (at least one when there are 2+ games)."""
    key = seed * (1 << 20) + game
    games = torch.unique(key)
    n_val = min(len(games) - 1, max(1, round(holdout * len(games)))) if holdout > 0 and len(games) > 1 else 0
    perm = torch.randperm(len(games), generator=torch.Generator().manual_seed(rng_seed))
    val = torch.isin(key, games[perm[:n_val]])
    return ~val, val


def soft_targets(a: torch.Tensor, mask: torch.Tensor, n_ord: int, smooth: float) -> torch.Tensor:
    """One-hot targets with `smooth` mass spread over the legal neighbours a-1, a+1 (levels < n_ord only).

    Rows with no legal neighbour (e.g. the price shield, choice 32) stay one-hot."""
    n = mask.shape[1]
    oh = F.one_hot(a, n).float()
    lo, hi = (a - 1).clamp(min=0), (a + 1).clamp(max=n - 1)
    ordinal = a < n_ord
    lv = ordinal & (a - 1 >= 0) & mask.gather(1, lo[:, None])[:, 0]
    rv = ordinal & (a + 1 < n_ord) & mask.gather(1, hi[:, None])[:, 0]
    nb = torch.zeros_like(oh)
    nb.scatter_add_(1, lo[:, None], lv[:, None].float())
    nb.scatter_add_(1, hi[:, None], rv[:, None].float())
    cnt = nb.sum(1, keepdim=True)
    s = smooth * (cnt > 0).float()
    return (1 - s) * oh + s * nb / cnt.clamp(min=1)


def head_terms(out, masks, actions, smooth: float = 0.0):
    """{head: (summed CE, n correct, n rows, n top-3 hits)} over rows where the head was used with a legal action.

    `smooth` > 0 turns the CE of the ORDINAL heads into a soft-target CE (training only; evaluation uses 0)."""
    terms = {}
    for h in HEADS:
        a = actions[h]
        ok = (a >= 0) & masks[h].gather(1, a.clamp(min=0)[:, None])[:, 0]
        if not ok.any():
            continue
        logits = ExpertPolicy.masked_logits(out[h][ok], masks[h][ok])
        if smooth > 0 and h in ORDINAL:
            t = soft_targets(a[ok], masks[h][ok], ORDINAL[h], smooth)
            ce = -(t * F.log_softmax(logits, -1)).sum()
        else:
            ce = F.cross_entropy(logits, a[ok], reduction="sum")
        top3 = (logits.topk(min(3, logits.shape[1]), -1).indices == a[ok][:, None]).any(-1).sum().item()
        terms[h] = (ce, (logits.argmax(-1) == a[ok]).sum().item(), int(ok.sum()), top3)
    return terms


def _batch(d, idx, device):
    return (d["flat"][idx].to(device), d["slot"][idx].to(device),
            {h: m[idx].to(device) for h, m in d["masks"].items()},
            {h: a[idx].to(device) for h, a in d["actions"].items()})


@torch.no_grad()
def evaluate(model, d, rows: torch.Tensor, device, batch: int) -> dict:
    model.eval()
    ce, hit, top3, cnt = ({h: 0.0 for h in HEADS}, {h: 0 for h in HEADS}, {h: 0 for h in HEADS}, {h: 0 for h in HEADS})
    for i in range(0, len(rows), batch):
        flat, slot, masks, actions = _batch(d, rows[i:i + batch], device)
        for h, (c, k, n, k3) in head_terms(model(flat, slot), masks, actions).items():
            ce[h] += c.item()
            hit[h] += k
            top3[h] += k3
            cnt[h] += n
    used = [h for h in HEADS if cnt[h]]
    return {"loss": sum(ce[h] / cnt[h] for h in used) if used else None,
            "accuracy": {h: hit[h] / cnt[h] for h in used},
            "top3_accuracy": {h: top3[h] / cnt[h] for h in used if h in ORDINAL},
            "samples": {h: cnt[h] for h in used}}


def train_bc(teacher: str, data, out, epochs: int = 30, batch: int = 1024, lr: float = 1e-3, holdout: float = 0.1,
             hidden: int = 256, seed: int = 0, metrics=None, patience: int = 4, weight_decay: float = 1e-2,
             dropout: float = 0.0, ordinal_smooth: float = 0.0, cosine: bool = False) -> dict:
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

    model = ExpertPolicy(hidden, dropout)
    model.set_normalisation(*ExpertPolicy.compute_normalisation(d["flat"][train_rows]))
    model.to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=weight_decay)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(1, epochs)) if cosine else None
    gen = torch.Generator().manual_seed(seed)
    history, val_history = [], []
    best_val, best_epoch, best_state, bad = float("inf"), 0, None, 0
    for epoch in range(epochs):
        model.train()
        perm = train_rows[torch.randperm(len(train_rows), generator=gen)]
        total, batches = 0.0, 0
        for i in range(0, len(perm), batch):
            flat, slot, masks, actions = _batch(d, perm[i:i + batch], device)
            terms = head_terms(model(flat, slot), masks, actions, ordinal_smooth)
            if not terms:
                continue
            loss = sum(c / n for c, _, n, _ in terms.values())  # each head weighs the same
            opt.zero_grad()
            loss.backward()
            opt.step()
            total += loss.item()
            batches += 1
        if sched:
            sched.step()
        history.append(total / max(batches, 1))
        if len(val_rows):
            val_history.append(evaluate(model, d, val_rows, device, batch)["loss"])
            if val_history[-1] < best_val:
                best_val, best_epoch, bad = val_history[-1], epoch + 1, 0
                best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            else:
                bad += 1
        print(f"epoch {epoch + 1}/{epochs} train_loss {history[-1]:.4f}"
              + (f" val_loss {val_history[-1]:.4f} best_epoch {best_epoch}" if val_history else ""), flush=True)
        if len(val_rows) and bad >= patience:
            print(f"early stop: no val improvement for {patience} epochs", flush=True)
            break
    epochs_run = len(history)
    if best_state is not None:
        model.load_state_dict(best_state)
    else:  # no held-out games: the last epoch is the model
        best_epoch = epochs_run

    train_eval = evaluate(model, d, train_rows, device, batch)
    val_eval = (evaluate(model, d, val_rows, device, batch) if len(val_rows)
                else {"loss": None, "accuracy": {}, "top3_accuracy": {}, "samples": {}})
    games = lambda m: len(torch.unique((d["seed"] * (1 << 20) + d["game"])[m]))  # noqa: E731
    result = {"teacher": teacher, "epochs": epochs, "epochs_run": epochs_run, "best_epoch": best_epoch,
              "device": str(device), "train_loss": train_eval["loss"], "train_loss_history": history,
              "val_loss": val_eval["loss"], "val_loss_history": val_history,
              "heldout_accuracy": val_eval["accuracy"], "heldout_top3_accuracy": val_eval["top3_accuracy"],
              "train_accuracy": train_eval["accuracy"],
              "samples": {"rows": len(d["error"]), "train": len(train_rows),
                          "val": len(val_rows), "train_games": games(train_mask), "val_games": games(val_mask),
                          "train_per_head": train_eval["samples"], "val_per_head": val_eval["samples"]},
              "teacher_conversion_error_mean": conv}
    seeds = sorted(set(d["seed"].tolist()))
    model.cpu()
    payload = model.to_payload(update=best_epoch, strategy=teacher,
                               config={"epochs": epochs, "batch": batch, "lr": lr, "holdout": holdout, "hidden": hidden,
                                       "seed": seed, "patience": patience, "weight_decay": weight_decay,
                                       "dropout": dropout, "ordinal_smooth": ordinal_smooth, "cosine": cosine},
                               extra={"data_seeds": seeds, "n_samples": result["samples"], "metrics": result})
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    torch.save(payload, out)
    mpath = Path(metrics) if metrics else Path(str(out) + ".metrics.json")
    mpath.write_text(json.dumps(result, indent=1))
    return result


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--teacher", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--epochs", type=int, default=30, help="maximum; early stopping usually ends sooner")
    ap.add_argument("--batch", type=int, default=1024)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--holdout", type=float, default=0.1)
    ap.add_argument("--hidden", type=int, default=256)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--metrics", default=None)
    ap.add_argument("--patience", type=int, default=4, help="epochs without a val-loss improvement before stopping")
    ap.add_argument("--weight-decay", type=float, default=1e-2, help="AdamW weight decay")
    ap.add_argument("--dropout", type=float, default=0.0, help="dropout after the trunk (off by default)")
    ap.add_argument("--ordinal-smooth", type=float, default=0.0,
                    help="mass spread over adjacent levels of price/markup/quantity/duration targets (off by default)")
    ap.add_argument("--cosine", action="store_true", help="cosine LR decay over --epochs")
    a = ap.parse_args(argv)
    r = train_bc(a.teacher, a.data, a.out, a.epochs, a.batch, a.lr, a.holdout, a.hidden, a.seed, a.metrics,
                 a.patience, a.weight_decay, a.dropout, a.ordinal_smooth, a.cosine)
    print(json.dumps({k: r[k] for k in ("best_epoch", "epochs_run", "train_loss", "val_loss", "heldout_accuracy",
                                        "heldout_top3_accuracy", "teacher_conversion_error_mean")}))


if __name__ == "__main__":
    main()
