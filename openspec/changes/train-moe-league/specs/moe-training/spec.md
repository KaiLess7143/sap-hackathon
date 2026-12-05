# Spec Delta

## Purpose
Train MoE agents that beat every single expert and the best rule bot in the league.

## ADDED Requirements

### Requirement: Two-phase training
Training SHALL first fit the router and encoder with experts frozen, then train all parameters with a
KL penalty of each expert to its starting weights and a load-balancing loss.

#### Scenario: Router learns from labels
- **WHEN** phase 1 supervised training ends
- **THEN** the router's top expert matches the best playout expert on held-out label states more often than any constant choice

### Requirement: League without held-out styles
The league SHALL sample rivals 40/30/20/10 from MoE snapshots, expert MLPs, rule bots and other
bots, and SHALL never include a style listed as held out by `evaluate-candidates`.

#### Scenario: Held-out style excluded
- **WHEN** a held-out style is in the roster config
- **THEN** training refuses to start

### Requirement: No router collapse
The run SHALL log mean router weight per expert per phase every update.

#### Scenario: Collapse alarm
- **WHEN** one expert gets more than 90% mean weight in both phases for 10 updates
- **THEN** the run logs a warning and doubles the load-balancing coefficient

### Requirement: Candidate checkpoints
Each combination SHALL save a checkpoint every 10 updates and publish the best by
`evaluate-candidates` to HF `moe/<combo>/` with a model card.

#### Scenario: Best checkpoint published
- **WHEN** a combination's run ends
- **THEN** its best checkpoint and evaluation table are on HF
