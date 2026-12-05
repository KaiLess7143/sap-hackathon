## Why

Step 2 of the MoE pipeline: one MLP expert per strategy kept by `catalog-strategies`. Experts are
trained by imitating their rule bot (behavior cloning), then improved with PPO while a KL penalty
keeps each one close to its own starting policy, so the experts stay different from each other.

## What Changes

- A v6 training environment (`env_v6.py`): one learner seat acting through `interface.py`, rivals
  from a configurable roster (rule bots, other experts, v5 PPO checkpoints through their own encoder).
- An imitation data generator: plays games locally on all CPU cores with `InterfaceBot` recording
  the teacher seats, writes shards of (flat, masks, action).
- `ExpertPolicy`: MLP 2x256 over the flat vector with one head per action head and a value head.
- Behavior-cloning trainer and PPO-with-KL fine-tuner, run on Colab T4 or locally.
- Checkpoints published to `UPBee/spicerush-moe` under `experts/<strategy>/` with a model card.

## Capabilities

### New Capabilities
- `strategy-experts`: one trained v6 expert per kept strategy, its data, training and acceptance.

## Impact

New: `bot/training/env_v6.py`, `bot/training/experts/` (`policy.py`, `datagen.py`, `bc.py`,
`ppo_kl.py`), configs under `bot/training/configs/experts/`, tests. Reads `interface.py`, `STYLES`.
