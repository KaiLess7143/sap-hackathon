# Design

## Context

See proposal.md. The reference source is lmarsanu/SpiceRush at 1144c9b17402ff915b6285eb0aecfedd45bafaf0, specifically SimulationEngine, AuctionService, GameService.calculateBatches, ContractService, ContractRefundCalculator, ScoringService and GameProperties.

## Goals / Non-Goals

Match economic transitions and accepted auction actions for a given ordered input stream and effective settings. Keep accelerated local training. HTTP authentication, SSE buffering and OS scheduling are transport concerns, not simulated services. Full server integration remains a separate validation layer; do not claim unrun checks passed.

## Decisions

- Use a virtual millisecond clock with explicit bid submissions and auction polls. Preserve accepted bid history, cooldown across rounds, strict deadlines, leading-bid rejection, closing fallback and zone batching. Sequential order is injectable because upstream's set iteration does not define a portable order; seeded order supplies training diversity.
- Train with multiple decisions per auction window, not one sealed bid. Select an open round for each decision; parallel rounds remain simultaneously open and visible. Shuffle request arrival order by episode RNG to avoid permanently favoring team zero. Advance fixed virtual intervals independent of bids so vectorized rollouts remain aligned.
- Centralize effective economic/auction settings. Defaults match upstream; config overrides use actual game settings. Read map YAML or normalized runtime JSON; support arbitrary external IDs without confusing them with tensor indices. Reject training maps beyond encoder capacity instead of truncating.
- Use Java round semantics and integer largest-remainder allocation. Keep all money/refunds as integers. Honor active and lifetime contract budgets, terminal phases, and classification metadata.
- Expand observations with store-zone links, public auction snapshots and own per-supplier/per-store contract aggregates. Never expose private opponent inventory, prices or contracts by default. Version checkpoints and include settings; old checkpoints must be retrained.
- Validate focused edge cases, complete seeded games, training smoke and reference Java differential scenarios. Reference source hashes prevent silently comparing against a different upstream implementation.

## Risks / Trade-offs

- More auction decisions increase rollout cost → configurable decision interval, no wall-clock sleeps.
- Unspecified equal-price queue order and hash-set auction order → stable insertion order and explicit replay order; document this boundary.
- Simulator fidelity does not establish strategy quality → report rule parity separately from profit.

## Migration Plan

Create new checkpoints for the versioned observation space. Use the same game settings and map when training/evaluating. Roll back via the feature branch if necessary; existing checkpoint files remain untouched.
