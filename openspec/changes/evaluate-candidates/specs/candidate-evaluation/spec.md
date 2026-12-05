# Spec Delta

## Purpose
One harness that every training step and the final selection use to compare agents.

## ADDED Requirements

### Requirement: Fixed seed sets
The harness SHALL keep a selection seed set and a held-out seed set; held-out seeds SHALL only be
used by the final selection.

#### Scenario: Held-out seeds protected
- **WHEN** a training run asks for held-out seeds
- **THEN** the harness refuses unless `--final` is passed

### Requirement: Held-out styles
The harness SHALL publish `configs/eval/held_out_styles.yaml`, listing at least 3 rule-bot styles
that training must not use.

#### Scenario: Training reads the list
- **WHEN** `train-moe-league` starts
- **THEN** it loads this file and excludes those styles

### Requirement: Paired report
For each candidate the report SHALL give mean and SD of net worth, the paired 95% interval of the
difference to a reference, qualification rate, mean rank, stores owned, and the reconciled money
breakdown, per lobby preset.

#### Scenario: Reconciliation
- **WHEN** a game ends
- **THEN** cash + inventory + contract refund equals net worth for every team, or the run fails
