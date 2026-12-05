# Spec Delta

## Purpose
A catalog of distinct SpiceRush strategies, each written down and implemented as a rule bot, from
which one MoE expert per strategy is trained.

## ADDED Requirements

### Requirement: Written strategy spec
Each strategy SHALL have a spec file stating its auction rule, pricing rule, supply rule, the public
signals it reacts to, the conditions under which it changes behavior, and the situation it is
expected to win in.

#### Scenario: Spec is enough to reimplement
- **WHEN** another agent reads only the spec file
- **THEN** it can predict the bot's bid, price and contract choices in a given public state

### Requirement: Legal, qualifying rule bot
Each strategy SHALL have a rule bot in `STYLES` that uses only public data and its own state, and
that finishes simulated games with no exception and no rejected action.

#### Scenario: Smoke test
- **WHEN** the bot plays 20 seeds of a 20-team default-map game against a mixed roster, with 10-second auction rounds
- **THEN** it raises no exception, has no rejected actions, and wins a store in at least 18 of 20 games

### Requirement: Independence test
The catalog SHALL keep only strategies that are independent of each other. Two strategies are
independent if (a) their bots choose a different action in at least 30% of the same recorded states
(actions compared after conversion to the shared interface, `define-agent-interface`), and (b)
neither beats the other in every paired seed. Pairs that fail merge into one strategy.

#### Scenario: Near-duplicate strategies merge
- **WHEN** two bots agree on 80% of recorded actions
- **THEN** the report marks them as one strategy and keeps the one with the higher mean net worth

#### Scenario: Strictly dominated strategy merges
- **WHEN** bot A beats bot B in all 20 paired seeds
- **THEN** B is dropped unless it differs from every kept strategy in at least 30% of actions

### Requirement: Catalog report
The change SHALL end with a report listing every kept strategy: mean and SD of net worth,
qualification rate, mean stores owned, and pairwise action-difference and paired-win tables.

#### Scenario: Expert count is defined
- **WHEN** the report is committed
- **THEN** the number of kept strategies is the number of experts `train-strategy-experts` trains
