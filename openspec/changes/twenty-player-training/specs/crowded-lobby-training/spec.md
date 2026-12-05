# Spec Delta

## Purpose

Enables reliable training and comparison of SpiceRush agents in crowded 20-player games while keeping store qualification and checkpoint compatibility visible.

## ADDED Requirements

### Requirement: Twenty-player observations
The training observation SHALL represent all 19 opposing teams in a 20-player match using stable, public-only rival summaries.

#### Scenario: Full lobby
- **WHEN** a learner observes a game with 19 opponents
- **THEN** the observation contains one fixed slot per opponent and preserves each opponent's public data

#### Scenario: Smaller technical fixture
- **WHEN** a unit fixture has fewer than 19 opponents
- **THEN** unused rival slots are zero padded and the observation length remains fixed

#### Scenario: Excess opponents
- **WHEN** a game has more opponents than the observation supports
- **THEN** training rejects the game with a capacity error

### Requirement: Explicit checkpoint transfer
A policy trained with the previous rival capacity SHALL be rejected by ordinary loading and SHALL be usable in the new observation only through an explicit transfer that preserves the previous behavior for unchanged inputs.

#### Scenario: Direct old load
- **WHEN** a previous-version checkpoint is loaded for a 20-player evaluation
- **THEN** the loader reports incompatibility and does not silently truncate rivals

#### Scenario: Transferred policy
- **WHEN** a compatible previous-version checkpoint is transferred to the new observation
- **THEN** the policy retains its predictions for prior input fields and starts the added rival fields with neutral weights

### Requirement: Twenty-player tournament
Strategic evaluations SHALL run with at least 20 teams, rotate the candidate's seat, and report mean net worth, score deviation, rank, and the number of episodes where the candidate owns a store.

#### Scenario: Valid tournament
- **WHEN** a candidate is evaluated on specified seeds against 19 opponents
- **THEN** the output includes the seed set, roster, mean net worth, score deviation, mean rank, and store qualification count

#### Scenario: Undersized strategic evaluation
- **WHEN** an evaluation requests fewer than 19 opponents
- **THEN** it rejects the request before running episodes

### Requirement: Store qualification in training
The training signal SHALL penalize completing the auction without a store more than the maximum profit expected from simply retaining starting cash.

#### Scenario: No store after auction
- **WHEN** the learner enters the playing phase without owning a store
- **THEN** it receives a one-time negative reward and the episode is recorded as unqualified

### Requirement: Store qualification for every candidate
Every rule opponent SHALL bid for a first store, including one-zone stores when needed, and avoid buying a second store when doing so consumes the remaining qualification opportunities. Tournament results SHALL subtract at least 300,000 from the competitive score of every evaluated team without a store and mark a candidate as finalist eligible only if it qualifies in every evaluated episode. Official net worth SHALL remain separately visible.

#### Scenario: Crowded auction
- **WHEN** a team lacks a store and remaining stores approach the number of unqualified teams
- **THEN** it raises its first-store bid budget and considers every open store type

#### Scenario: Unqualified candidate
- **WHEN** a candidate has a high raw net worth but no store in any episode
- **THEN** its tournament score includes the no-store penalty and it is ineligible as a finalist
