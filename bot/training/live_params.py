"""Bounded auction overrides, frozen and recorded before a live game starts."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path


LIMITS = {
    "rule:winner": {"first_max": (0.65, 1.0), "keep": (0, 30000)},
    "rule:apex": {"first_max": (0.60, 0.85), "working_cash_fraction": (0.08, 0.30)},
}


def resolve_live_assignment(spec, team, logs):
    """The third live team can try a Winner variant at the next game boundary."""
    if spec != "rule:climber":
        return spec, None
    path = Path("runs/live-params/climber.json")
    if not path.is_file():
        return spec, None
    try:
        data = json.loads(path.read_text())
        if (not isinstance(data, dict) or data.get("team") != team
                or team != "Echipa 14" or data.get("bot") != "rule:winner"):
            raise ValueError("unsupported team assignment")
        logs.rec("events.jsonl", kind="assignment", requested=spec, effective="rule:winner", team=team)
        logs.say(f"assignment team={team} requested={spec} effective=rule:winner")
        return "rule:winner", str(path)
    except (OSError, ValueError, TypeError):
        logs.say("assignment rejected; keeping requested bot")
        return spec, None


def apply_live_params(bot, spec, filename, logs):
    agent = getattr(bot, "primary", bot)
    cfg = getattr(agent, "cfg", {})
    baseline = dict(cfg)
    applied, revision = {}, "main-baseline"
    # A frozen final release must ignore mutable parameter files, including
    # runs/live-params/<bot>.json, which is intentionally outside Git.
    if os.environ.get("SPICERUSH_FINAL_LOCKED_PARAMS") == "1":
        filename = None
    if not filename and spec in LIMITS:
        candidate = Path("runs/live-params", spec.partition(":")[2] + ".json")
        if os.environ.get("SPICERUSH_FINAL_LOCKED_PARAMS") != "1" and candidate.is_file():
            filename = candidate
    if filename:
        try:
            data = json.loads(Path(filename).read_text())
            if not isinstance(data, dict):
                raise ValueError("parameter record must be an object")
            if data.get("bot") != spec:
                raise ValueError("bot identity differs from parameter file")
            changes = data["parameters"]
            if not isinstance(changes, dict) or set(changes) - set(LIMITS.get(spec, {})):
                raise ValueError("unsupported parameter override")
            # Validate the whole record before mutating anything.
            for name, value in changes.items():
                low, high = LIMITS[spec][name]
                if (isinstance(value, bool) or not isinstance(value, (int, float))
                        or not math.isfinite(value) or not low <= value <= high
                        or name not in cfg):
                    raise ValueError(f"invalid auction parameter {name}")
            applied = dict(changes)
            revision = str(data.get("revision", "unversioned"))[:160]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            logs.say(f"parameter overrides rejected; using main baseline: {type(exc).__name__}")
    cfg.update(applied)
    snapshot = {"bot": spec, "agent": type(agent).__name__, "revision": revision,
                "baseline": baseline, "overrides": applied, "effective": dict(cfg)}
    Path(logs.dir, "parameters.json").write_text(json.dumps(snapshot, indent=2, default=str) + "\n")
    logs.rec("events.jsonl", kind="parameters", **snapshot)
    logs.say(f"parameters revision={revision} overrides={applied}")
    return snapshot
