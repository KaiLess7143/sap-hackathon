"""Explicitly transfer a 15-rival V4 policy to the 19-rival V5 input.

Only the first encoder layer changes shape. The new rival columns start at
zero, while the trailing supplier columns keep their learned weights.
Optimizer moments are discarded because their first-layer shape changed.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
from pathlib import Path

import torch
import yaml

from .checkpoint import checkpoint_payload, map_fingerprint
from .env import ActionSpaceSizes, MAX_SUPPLIERS, OBSERVATION_VERSION, RIVAL_FEATURES
from .policy import SpiceRushPolicy
from .simulator.map_loader import load_map
from .simulator.rules import REFERENCE_REVISION, SIMULATOR_VERSION


def transfer_policy(source: dict, policy: SpiceRushPolicy, game_map) -> None:
    """Load only compatible V4 actor weights into a fresh V5 policy."""
    if source.get("observation_version") != 4 or OBSERVATION_VERSION != 5:
        raise ValueError("Transfer requires a V4 source and a V5 destination")
    if (source.get("simulator_version") != SIMULATOR_VERSION or
            source.get("reference_revision") != REFERENCE_REVISION or
            source.get("map_fingerprint") != map_fingerprint(game_map) or
            source.get("action_sizes") != asdict(policy.sizes)):
        raise ValueError("Source simulator, map, or action space is incompatible")

    old = source["policy"]
    new = policy.state_dict()
    key = "encoder.0.weight"
    old_first, new_first = old[key], new[key]
    if new_first.shape[0] != old_first.shape[0] or new_first.shape[1] - old_first.shape[1] != 4 * RIVAL_FEATURES:
        raise ValueError("Unexpected encoder width for the 15-to-19 rival transfer")
    prefix = old_first.shape[1] - MAX_SUPPLIERS
    new_first.zero_()
    new_first[:, :prefix] = old_first[:, :prefix]
    new_first[:, -MAX_SUPPLIERS:] = old_first[:, -MAX_SUPPLIERS:]
    for name, value in old.items():
        if name == key:
            continue
        if name not in new or new[name].shape != value.shape:
            raise ValueError(f"Incompatible V4 weight: {name}")
        new[name] = value
    policy.load_state_dict(new)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, help="V4 checkpoint")
    parser.add_argument("--config", required=True, help="V5 twenty-player YAML")
    parser.add_argument("--output", required=True, help="New V5 checkpoint")
    args = parser.parse_args()
    with open(args.config) as file:
        config = yaml.safe_load(file)
    if config["game"]["num_opponents"] != 19:
        parser.error("V5 transfer target must have 19 opponents")
    game_map = load_map(config["game"].get("map_path"))
    sizes = ActionSpaceSizes(num_suppliers=len(game_map.suppliers))
    policy = SpiceRushPolicy(sizes)
    transfer_policy(torch.load(args.source, map_location="cpu"), policy, game_map)
    optimizer = torch.optim.Adam(policy.parameters(), lr=config["ppo"]["learning_rate"])
    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    torch.save(checkpoint_payload(policy, optimizer, -1, config, game_map), destination)
    print(f"Transferred V4 actor into V5 20-player checkpoint: {destination}")


if __name__ == "__main__":
    main()
