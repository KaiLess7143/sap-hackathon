# Spec Delta

## Purpose
One policy that combines the strategy experts, weighting them by what it reads about the game and
the rivals.

## ADDED Requirements

### Requirement: Mixture policy
For each action head the policy SHALL output `p(a) = sum_k w_k * p_k(a)`, where `p_k` is expert k's
masked distribution and `w` the router weights (non-negative, summing to 1). Masked choices SHALL
have probability 0.

#### Scenario: One-hot router reproduces an expert
- **WHEN** the router weights are one-hot on expert k
- **THEN** every head's distribution equals expert k's

### Requirement: Context encoder reads the tokens
The router SHALL depend on the entity tokens only through a transformer encoder that respects the
token padding mask.

#### Scenario: Padding is ignored
- **WHEN** padded token rows change
- **THEN** the router weights do not change

### Requirement: Experts load from checkpoints
The MoE SHALL be built from a list of expert checkpoints (`kind="expert"`, version-checked) and
SHALL support freezing them.

#### Scenario: Frozen experts get no gradient
- **WHEN** experts are frozen and a loss is backpropagated
- **THEN** expert parameters have no gradient and router/encoder parameters do

### Requirement: Auxiliary heads
The context encoder SHALL feed auxiliary heads: per-rival next public event (kind and value), per-
rival style class (simulator labels only), and P(win) for a proposed bid on the current store.

#### Scenario: Auxiliary loss is optional
- **WHEN** a batch has no labels for a head
- **THEN** that head adds no loss

### Requirement: Router diagnostics
The model SHALL expose the router weights per decision for logging.

#### Scenario: Router usage logged
- **WHEN** an evaluation game runs
- **THEN** the mean weight per expert per phase is reported
