# Spec Delta

## Purpose

Provide reproducible local games whose economic and auction outcomes follow the pinned competition server rules.

## ADDED Requirements

### Requirement: Economic rule fidelity
The simulator SHALL apply configurable game settings, Java-compatible rounding, proportional shared inventory, contract lifecycle, refund budgets and final net worth according to the pinned reference.

#### Scenario: Queued contract reaches its deadline
- **WHEN** a prepaid contract remains queued at its end tick
- **THEN** it expires without delivery or refund before activation is attempted.

#### Scenario: Half-unit demand
- **WHEN** customer demand evaluates to a positive half integer
- **THEN** it rounds upward as in the Java server.

### Requirement: Timed incremental auctions
The simulator SHALL accept repeated bids before deadlines, enforce team cooldown and leading-bid rules, preserve bid history and resolve sequential or zone-parallel auctions including affordability fallback.

#### Scenario: Parallel oversubscription
- **WHEN** a team leads multiple rounds but cannot afford all awards
- **THEN** rounds close in descending high-bid order and later rounds consider lower accepted bids.

#### Scenario: Rejected attempt consumes cooldown
- **WHEN** an admitted attempt is rejected for being below the high bid
- **THEN** another immediate attempt by that team is rate limited across all rounds.

### Requirement: Training uses observable game state
Training SHALL use repeated auction decisions and expose public auction state and own supply commitments. It MUST NOT silently truncate oversized maps or load incompatible checkpoints.

#### Scenario: Private opponent contract changes
- **WHEN** a rival changes a queued contract with public state otherwise unchanged
- **THEN** the learner observation does not reveal the private contract.

#### Scenario: Legacy checkpoint
- **WHEN** a checkpoint with an older observation schema is loaded
- **THEN** loading fails with a retraining instruction.

### Requirement: Reproducible validation
Validation SHALL report the reference revision and compare representative outcomes, including edge cases, without presenting simulator-only checks as live-server parity.

#### Scenario: Divergent reference result
- **WHEN** a compared state differs in money, stock, contract state or rating beyond declared numerical tolerance
- **THEN** validation fails with the divergent field.
