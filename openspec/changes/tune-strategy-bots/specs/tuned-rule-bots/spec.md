## ADDED Requirements

### Requirement: Tunable rule bots
Each of the 15 rule bots SHALL declare a `PARAM_SPACE` (name, lower bound, upper bound, default, type)
and SHALL read every tunable value through a parameter MLP evaluated on public and own-state features only.

#### Scenario: Untrained MLP reproduces the rule bot
- **WHEN** a bot runs with a freshly initialized parameter MLP
- **THEN** every parameter equals its declared default, for every input

#### Scenario: Order fits free supplier capacity
- **WHEN** a bot signs a contract
- **THEN** the quantity per tick does not exceed the supplier's `capacity_per_tick − usedCapacity`

### Requirement: Opponent memory
Each bot SHALL adapt to rival behavior through three memory channels: aggregated in-game rival statistics
from public data, a learned recurrent state of 8 values reset at the start of each game, and per-`teamName`
statistics carried between games of a series.

#### Scenario: Reaction inside a game
- **WHEN** the observed share of aggressive bidders or dumping rivals changes during a game
- **THEN** the bot's parameter vector is recomputed at its next decision from the updated features

#### Scenario: Series games differ
- **WHEN** a series moves to its next game
- **THEN** the map and settings are redrawn, each rival keeps its style (60%), perturbs its parameters by up to ±20% (25%) or switches style (15%), and up to 15% of teams leave and up to 15% join

#### Scenario: Memory across a series
- **WHEN** a series' second or third game starts with rivals seen in earlier games
- **THEN** the bot's first decisions already use those rivals' stored auction and pricing statistics

### Requirement: Map-independent training
Every tuning game SHALL run on a randomly generated map (Default in 20% of games), and bot features SHALL
contain no store, zone or supplier identifiers and no absolute map values.

#### Scenario: Unseen maps
- **WHEN** a tuned bot plays 200 games on random maps never used in tuning
- **THEN** its results are reported separately from its Default-map results

### Requirement: Simulation-based tuning
The tuner SHALL optimize each bot's MLP weights with CMA-ES (constant parameters), then OpenAI-ES (full MLP),
using common random numbers within a generation. Games SHALL be grouped in series of 3 with the same rivals;
a series scores the mean of its 3 net-worth percentiles plus 0.5 × the lowest one, where a game without a
store scores −1, and a candidate's fitness is the mean series score.

#### Scenario: Export only improvements
- **WHEN** phase B does not beat phase A on 200 held-out games (paired 95% interval above 0)
- **THEN** phase A's constant parameters are exported instead

#### Scenario: Resume after interruption
- **WHEN** a Colab session stops mid-run
- **THEN** `tune_es.py --resume` continues from the last generation saved on Drive

### Requirement: Held-out evaluation
Rival styles `style_switcher` and `zone_portfolio` and seeds ≥ 10000 SHALL never be used during tuning,
and the final ranking SHALL be computed only on them.

#### Scenario: Final ranking
- **WHEN** tuning finishes
- **THEN** `results.md` reports, for each bot, untuned vs tuned percentile, CVaR, DNQ rate and mean net worth with 95% intervals on held-out games
