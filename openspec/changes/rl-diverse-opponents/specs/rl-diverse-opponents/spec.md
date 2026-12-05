# Spec Delta

## Purpose

Measures learned SpiceRush policies against varied legal opponents using fair action order and only publicly observable rival history.

## ADDED Requirements

### Requirement: Fair contract order
Simulator evaluation SHALL avoid granting the learner a fixed first action each PLAYING tick and SHALL rank tied opponents conservatively.

#### Scenario: Equal supplier offers
- **WHEN** multiple teams submit equal-price contracts in the same tick
- **THEN** the learner's position in their action order varies with the episode seed

### Requirement: Public rival summaries
The policy observation SHALL expose stable, padded summaries of public rival bids, balances, revenue and recent supplier use without exposing private contracts.

#### Scenario: Private contract mutation
- **WHEN** a rival's private queued contract changes while public values remain the same
- **THEN** the learner's observation remains the same

#### Scenario: Public auction and supplier changes
- **WHEN** a public auction high bid or supplier used capacity changes
- **THEN** the corresponding rival or supplier summary changes

### Requirement: Diverse holdout tournament
The evaluation SHALL compare candidate policies and distinct legal opponent styles on fixed seeds with at least ten player teams, reporting net worth, rank and qualification.

#### Scenario: Finalist comparison
- **WHEN** finalists are evaluated on a specified holdout seed set
- **THEN** each result reports the seed set, opponents, mean net worth, mean rank and qualified episodes

#### Scenario: Undersized lobby
- **WHEN** an evaluation requests fewer than ten player teams
- **THEN** the evaluator rejects that request before running episodes

### Requirement: Versioned model input
An observation change SHALL reject incompatible checkpoints and require a new model trained for that input.

#### Scenario: Old checkpoint
- **WHEN** a version-two checkpoint is loaded by the version-three evaluator
- **THEN** loading fails with a retraining instruction
