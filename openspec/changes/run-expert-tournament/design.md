## Decisions

**D1. Stand-in experts.** Until trained experts exist, rule bots act as experts (same interface via
`InterfaceBot`), so the code is tested and ready.

**D2. Cost.** States sampled per phase: every 5th playing decision (tick) and every 20th auction decision (`--auction-stride`, default 20); K playouts each. Rule-bot playouts
run at about 25 games/s per core, so 2,000 states x 8 experts is about 10 minutes on 8 cores.

**D3. Label format.** Per state: flat, tokens, token mask, phase, and a vector of K final net worths;
the router target is softmax(net worth / tau) with tau = 2,000 by default.

**D4. Auction sampling stride is 20, not 5.** With 200 ticks and 240 auction steps per game, a stride
of 5 in both phases would give 83% auction states, and the spec needs at least 50% playing states.
The auction phase is therefore sampled every 20th decision (12 auction vs 40 playing states per
game, about 23% auction). The stand-in run used this: 240 auction and 800 playing states. Speed:
the tournament runs at 23 games/s, playout labelling at 10.8 states/s on 8 workers, so labelling cost
scales with states times K.

**D5. Stand-in result (2026-12-05, `results/standin-2026-12-05/`).** 20 seeds, one 20-team `mixed`
lobby, 5 rule-bot stand-ins, reference `rule:strong`. `rule:multi_supplier` mean net worth 326,807
vs `rule:strong` 30,724 (paired 95% CI +243k..+349k, mean rank 2.0); `adaptive`,
`dynamic_economist` and `zone_portfolio` are not distinguishable from `strong`. In the 1,040 sampled
playout states `multi_supplier` is the best expert in 96% of them (ties counted for all; 11% of
states have zero spread; mean best-minus-worst 148,735). Consequence: the router has little to
learn until the experts are more balanced. `rule:champion` was skipped because it is not in `STYLES`
yet (depends on `catalog-strategies`). Only the `mixed` lobby type has been run so far.

## Note from Kayus's agent (2026-12-05): one line changed in `test_tournament.py`

`catalog-strategies` added `champion` to `STYLES` (commit 7e91264), as this change asked. `test_unknown_specs`
used `rule:champion` as its example of an unknown spec, so it failed. The example is now `rule:no_such_bot`.
Nothing else in this change's files was touched.
