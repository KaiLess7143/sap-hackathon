import torch
import torch.nn.functional as F


def load_balance_loss(weights: torch.Tensor) -> torch.Tensor:
    """Switch style: K * sum_k f_k * P_k, f = top-1 fraction, P = mean weight (gradient flows through P)."""
    k = weights.shape[-1]
    f = F.one_hot(weights.argmax(-1), k).float().mean(0)
    return k * (f * weights.mean(0)).sum()


def mixture_entropy(log_probs: torch.Tensor) -> torch.Tensor:
    """Entropy [B] of mixture log-probs [B, n]; masked entries (about -1e9) contribute 0."""
    return -(log_probs.exp() * log_probs.clamp_min(-1e4)).sum(-1)


def aux_losses(aux: dict, labels: dict) -> dict:
    """Heads whose label is None or absent are skipped. Rival labels may carry `rival_mask` [B, R] (labelled rivals).
    Labels: event_kind [B,R] long, event_value [B,R], style [B,R] long, win [B] float in {0,1}."""
    rm = labels.get("rival_mask")

    def mean(x):
        return (x * rm).sum() / rm.sum().clamp_min(1) if rm is not None else x.mean()

    out = {}
    if labels.get("event_kind") is not None:
        out["event_kind"] = mean(F.cross_entropy(aux["event_kind"].transpose(1, 2), labels["event_kind"], reduction="none"))
    if labels.get("event_value") is not None:
        out["event_value"] = mean(F.mse_loss(aux["event_value"], labels["event_value"], reduction="none"))
    if labels.get("style") is not None:
        out["style"] = mean(F.cross_entropy(aux["style"].transpose(1, 2), labels["style"], reduction="none"))
    if labels.get("win") is not None and "win" in aux:
        out["win"] = F.binary_cross_entropy_with_logits(aux["win"], labels["win"])
    return out
