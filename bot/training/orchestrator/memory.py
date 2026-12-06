"""JSON memory of finished games. Atomic writes; a corrupt file falls back to the seeded prior."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

PRIOR = Path(__file__).with_name("seed_memory.json")


def _read(path) -> dict:
    d = json.loads(Path(path).read_text())
    if not isinstance(d, dict) or not isinstance(d.get("records"), list):
        raise ValueError("bad memory")
    d["records"] = [r for r in d["records"] if isinstance(r, dict) and "features" in r and "plan" in r and "score" in r]
    return d


def atomic_write(path, data: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f, sort_keys=True)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def load_prior() -> dict:
    try:
        return _read(PRIOR)
    except Exception:  # noqa: BLE001
        return {"version": 1, "records": [], "best_single": None}


def load(path=None) -> dict:
    """path file if valid, else the seeded prior, else empty. Never raises."""
    if path:
        try:
            return _read(path)
        except Exception:  # noqa: BLE001
            pass
    return load_prior()


def append(path, record: dict) -> None:
    d = load(path)
    d["records"].append(record)
    d.setdefault("version", 1)
    atomic_write(path, d)


def make_record(source, features, plan, rank, teams, net_worth, qualified, names=(), field=None, game_id="") -> dict:
    score = (teams - rank) / max(1, teams - 1) if qualified else 0.0
    return {"id": game_id, "source": source, "features": features, "plan": plan, "rank": rank, "teams": teams,
            "net_worth": net_worth, "qualified": bool(qualified), "score": score,
            "field": field or {}, "team_names": sorted(names)}
