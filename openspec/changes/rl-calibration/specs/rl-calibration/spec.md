# Spec Delta

## Purpose

Provides a reproducible way to train and compare SpiceRush policies against a simulator checked against official game behavior before live deployment.

## ADDED Requirements

### Requirement: Reproducible map selection
The training environment SHALL load a bundled official default map when no override is supplied and SHALL use an explicit organizer map override when supplied.

#### Scenario: Default map
- **WHEN** training starts without a map override or sibling server checkout
- **THEN** the environment loads the bundled map and records its upstream source

#### Scenario: Organizer map
- **WHEN** training starts with an explicit map override
- **THEN** the environment loads that map instead of the bundled default

### Requirement: Simulator fidelity
The simulator SHALL reproduce documented scoring and contract timing behavior of the official game for deterministic validation scenarios.

#### Scenario: Contract and score validation
- **WHEN** a fixed scenario advances through contract activation, delivery, expiry, cancellation, and scoring
- **THEN** its contract states and net worth match the official rules at each compared tick

### Requirement: Comparable evaluation
Evaluation SHALL report fixed-seed mean net worth and rank for a learned policy and a heuristic baseline under the same game settings and opponents.

#### Scenario: Fixed-seed comparison
- **WHEN** both policies play the same specified episode seeds
- **THEN** the report includes each policy's mean net worth and mean rank, with limitations stated

### Requirement: Live deployment gate
Learned weights SHALL remain separate from the live bot until comparison with the official server demonstrates an advantage over the baseline.

#### Scenario: No live advantage established
- **WHEN** server comparison is unavailable or fails to show an advantage
- **THEN** the live bot continues to use its existing strategy
