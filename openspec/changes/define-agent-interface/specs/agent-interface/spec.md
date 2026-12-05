# Spec Delta

## Purpose
One observation and action contract shared by every learned agent (strategy experts, the MoE,
baselines) in the simulator and on the live server, so experts can be merged and deployed unchanged.

## ADDED Requirements

### Requirement: Public-only observation
The observation SHALL contain only map data, auction and leaderboard data that the server makes
public, the supplier endpoint's `usedCapacity`, and the agent's own state (cash, stores, stock,
prices, contracts). It SHALL NOT contain a rival's stock, prices, contracts or queued orders unless
the matching `GameRules` visibility flag is on.

#### Scenario: Rival private state is hidden
- **WHEN** a rival changes its price or signs a contract and the visibility flags are off
- **THEN** the agent's observation is identical to the one it would get without that change

#### Scenario: Same facts in the simulator and live
- **WHEN** the live adapter mirrors a server state into its engine and the simulator holds the same state
- **THEN** both produce identical flat vectors and identical entity tokens

### Requirement: Two views of one observation
Each observation SHALL provide a fixed-size flat vector (expert MLP input) and a set of entity tokens
with a padding mask (router input). Token types: one global token, one self token, one per store,
supplier and zone, and one per rival carrying that rival's last 8 public events and its cross-game
statistics.

#### Scenario: Flat vector size is fixed
- **WHEN** the map has fewer entities than the caps
- **THEN** the flat vector keeps its declared length, missing entities are zero, and the token padding mask marks them

#### Scenario: Map exceeds the caps
- **WHEN** the map has more than 32 stores, 12 zones or 10 suppliers, or more than 32 teams play
- **THEN** encoding raises an error naming the exceeded cap, and the live adapter switches to the backup rule bot

### Requirement: Action space with masks
Every decision SHALL be a set of discrete heads, each with a legality mask computed from the current
state, so a sampled action is always accepted by the server's validation.

Auction heads: `store` (pointer over open rounds) and `bid` with 12 choices: pass; minimum raise;
visible high bid ×1.05, ×1.10, ×1.25, ×1.50, ×2.00; cash ×0.02, ×0.05, ×0.10, ×0.20, ×0.35. A
non-pass bid SHALL be at least the minimum legal bid and at most the team's cash and `maxBid`.

Playing heads, per owned store: `price` with 33 choices (reservation price − 1 − 2k, k = 0..31,
at least 1; choice 32 is the shield price, ceil(reservation price), where demand is zero while the
shelf is empty); `contract` (none, sign, cancel the live contract of the store closest to its end:
lowest end tick, then lowest id); `supplier` (pointer); `markup` (+0 to +5
money units over list price); `quantity` (1/16 to 16/16 of min(shelf, the supplier's free capacity
from public `usedCapacity`), rounded down); `duration`
(0.2, 0.4, 0.6, 0.8, 1.0 of the maximum duration, at least 2 ticks).

#### Scenario: Illegal choices are masked
- **WHEN** the team owns 2 stores, or its cash is below the minimum legal bid
- **THEN** every non-pass bid choice is masked

#### Scenario: Minimum raise is exact
- **WHEN** the visible high bid on the chosen store is 700 and the minimum bid step is 1
- **THEN** the minimum-raise choice submits 701

#### Scenario: Whole-unit markup
- **WHEN** the supplier's list price is 20 and the markup choice is +3
- **THEN** the contract offers 23 per unit

### Requirement: No hidden strategy in the action mapping
Converting actions into engine calls SHALL enforce only the server's rules. It SHALL NOT reserve
cash, skip contracts or cap budgets on the agent's behalf; such choices belong to the strategy.

#### Scenario: Agent spends what it chooses
- **WHEN** the agent picks a legal bid of 35% of its cash
- **THEN** that amount is submitted unchanged

### Requirement: Action recording for imitation
The interface SHALL convert the engine calls a rule bot makes in one decision (bid, price, contract
sign or cancel) into the nearest legal interface action, and report the conversion error.

#### Scenario: Rule bot trajectory becomes training data
- **WHEN** a rule bot plays a full simulated game through the recorder
- **THEN** every decision yields an (observation, action, mask) record, the mean conversion error is below 5%, and the bot played through the interface reaches at least 95% of the original bot's mean net worth over 5 seeds

#### Scenario: Recorded quantity never exceeds the bot's
- **WHEN** a rule bot orders a quantity between two quantity choices
- **THEN** the recorder picks the lower choice, so an order that fit the supplier for the bot still fits

### Requirement: Cross-game rival memory
After each game the agent SHALL save public statistics per rival `teamName` (games seen, first-store
winning bid, maximum bid, stores won, final score, mean listed price when public) and SHALL load them
into the rival tokens of the next game. Rivals never seen get zeros and a "new" flag.

#### Scenario: Memory survives a restart
- **WHEN** game 2 starts with a rival that played game 1
- **THEN** that rival's token carries game 1's statistics

### Requirement: Version check
Checkpoints SHALL record `observation_version` 6 and `action_version` 1. Loading a checkpoint with
other versions into this interface SHALL fail with an error naming both versions.

#### Scenario: Old checkpoint as rival
- **WHEN** a v5 checkpoint (for example PPO40) is added to a league
- **THEN** it plays through the v5 encoder and is never loaded as a v6 expert
