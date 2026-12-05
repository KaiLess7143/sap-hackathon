# Spec Delta

## Purpose
Rank the experts and produce supervised labels for the router.

## ADDED Requirements

### Requirement: Paired tournament
The tournament SHALL play every participant in the same seeds with rotated seats, in at least three
lobby types (mostly rule bots, mostly experts, mixed), and report mean, SD, 95% paired interval,
qualification rate and stores owned per participant and lobby type.

#### Scenario: Seat rotation
- **WHEN** a seed is played
- **THEN** each participant has occupied every seat group across the rotation

### Requirement: Counterfactual playout labels
For each sampled state the labeler SHALL deep-copy the engine and rival bots, play the remaining game
once per expert controlling the agent seat with identical random seeds, and store the final net
worth per expert together with the state's observation.

#### Scenario: Identical futures except the agent
- **WHEN** two experts make the same decisions from a state
- **THEN** their playouts end with the same net worth

Sampling SHALL be every 5th playing decision and every 20th auction decision by default (both
configurable), because stride 5 in both phases would make auction states about 83% of the labels.

#### Scenario: Labels cover both phases
- **WHEN** labels are generated
- **THEN** at least 20% of states are auction states and at least 50% are playing states
