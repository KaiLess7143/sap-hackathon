"""Fail clearly instead of reusing weights trained against different rules."""
from dataclasses import asdict
import hashlib
import json

from .env import OBSERVATION_VERSION
from .simulator.rules import REFERENCE_REVISION, SIMULATOR_VERSION


def map_fingerprint(game_map):
    return hashlib.sha256(json.dumps(asdict(game_map), sort_keys=True).encode()).hexdigest()


def checkpoint_payload(policy, optimizer, update, config, game_map, opponent_snapshots=None):
    return {"policy": policy.state_dict(), "optimizer": optimizer.state_dict(), "update": update,
            "opponent_snapshots": opponent_snapshots or [],
            "observation_version": OBSERVATION_VERSION, "simulator_version": SIMULATOR_VERSION,
            "reference_revision": REFERENCE_REVISION, "config": config,
            "action_sizes": asdict(policy.sizes), "map_fingerprint": map_fingerprint(game_map)}


def validate_checkpoint(state, config=None, sizes=None, game_map=None):
    if (state.get("observation_version") != OBSERVATION_VERSION
            or state.get("simulator_version") != SIMULATOR_VERSION
            or state.get("reference_revision") != REFERENCE_REVISION):
        raise ValueError("Incompatible legacy simulator/observation checkpoint. Retrain without --resume; keep the old file for comparison.")
    if config is not None and state["config"]["game"] != config["game"]:
        raise ValueError("Resume game settings differ from checkpoint; use its original config or start a new run")
    if sizes is not None and state["action_sizes"] != asdict(sizes):
        raise ValueError("Checkpoint action space differs from map; retrain")
    if game_map is not None and state["map_fingerprint"] != map_fingerprint(game_map):
        raise ValueError("Checkpoint map differs from loaded map; retrain")
