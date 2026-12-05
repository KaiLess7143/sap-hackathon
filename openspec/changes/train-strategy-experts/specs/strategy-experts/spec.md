# Spec Delta

## Purpose
Trained v6 MLP experts, one per kept strategy, that play like their teacher and at least as well.

## ADDED Requirements

### Requirement: Imitation data from teacher bots
The data generator SHALL play 20-team default-map games with 10-second auction rounds, with the
teacher in at least 2 seats per game and a mixed rival roster, and record every teacher decision
through `InterfaceBot` as (flat vector, masks, action, conversion error). It SHALL use every local
CPU core.

#### Scenario: Shards are complete
- **WHEN** the generator runs N games for a teacher
- **THEN** it writes shards whose decision count matches the decisions the teacher made, with seeds recorded

### Requirement: Behavior-cloned expert
For each strategy the BC expert SHALL be trained with masked cross-entropy on every head and SHALL
report per-head accuracy on held-out games.

#### Scenario: BC expert plays like its teacher
- **WHEN** the BC expert replaces its teacher in 50 paired seeds
- **THEN** it qualifies in at least 48 and reaches at least 90% of the teacher's mean net worth

### Requirement: Input normalisation
The BC step SHALL compute per-feature `flat_mean` and `flat_std` on its training shards and store them
in the checkpoint; `ExpertPolicy` SHALL apply them before the first layer.

#### Scenario: Raw observations in, same output out
- **WHEN** a checkpoint is loaded and given a raw flat vector
- **THEN** the output equals the output of the normalised vector with the stored statistics

### Requirement: Tournament adapter
`experts/bot.py` SHALL provide `V6ExpertBot`, wrapping an expert checkpoint into an object with `team_id`,
`decide_auction` and `act_playing` that plays legal v1 actions, so the tournament can run
`expert:<checkpoint>` participants.

#### Scenario: Expert plays a game
- **WHEN** `V6ExpertBot` takes a seat in a 20-team simulated game
- **THEN** the game ends with no exception and no rejected action

### Requirement: PPO fine-tune that keeps the style
The PPO stage SHALL add `beta * KL(expert || BC expert)` to the loss, with beta a config value
(default 0.1), reward = change in net worth / 1000 plus the no-store penalty, and advantage
normalization per phase.

#### Scenario: Fine-tune helps and stays distinct
- **WHEN** the fine-tuned expert plays 50 paired seeds against its BC version's results
- **THEN** its mean net worth is not lower, and its action agreement with its own teacher stays above its agreement with every other teacher

### Requirement: Published checkpoints
Every accepted expert SHALL be uploaded to `UPBee/spicerush-moe` as `experts/<strategy>/expert.pt`
with `MODEL_CARD.md` (sha256, config, data seeds, BC and PPO results, rival roster).

#### Scenario: Reproducible download
- **WHEN** a teammate downloads an expert
- **THEN** `validate_v6` accepts it and the model card's sha256 matches
