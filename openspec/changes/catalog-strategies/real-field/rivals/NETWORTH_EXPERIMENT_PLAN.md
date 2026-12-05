# 500 tick net worth experiments: zone control and overlap

## Goal and score

Find a strategy whose final net worth reaches a **3.5M median at 500 ticks** on the captured 40 store / 14 zone practice map. Report mean, median, 25th percentile, qualification rate, revenue, and store ownership alongside the target. A high mean alone is not enough if a few unusually good games pull it up.

## Evidence from the captured games

- Practice game 1 leader Andrei finished at 3,272,438 net worth, 7,780,071 revenue, with stores 26 and 35. Their map value sums to 493.75; observed auction spend was 87,045. The second store arrived at round 34.
- Practice game 2 leader Nutmeg House finished at 2,530,504 net worth and 5,853,362 revenue, with stores 7 and 22. Their map value sums to 443.25; observed spend was 75,128 (the first five auction prices are absent). Their second store arrived at round 38.
- Kayus's earlier 500 tick simulator notes reported `winner` at 1.65M and `queue_jumper_t500` at 1.69M on the practice map. His newer commit `206dea0` reports a 3.33M **mean** for `winner` over 200 simulator games after changing auction timing, bid steps, second-store spend and supply. Its median is not reported yet. The held-out 3.5M median target is therefore plausible but not demonstrated; this search uses the updated `winner` as its baseline.
- `Winner._cap` currently rejects a second store whenever it shares a zone with the first. This rules out zone control before evaluation.

## Map structure and candidate portfolios

The engine assigns each zone's customers across its owned stores in proportion to store rating. A team's share in a zone is the sum of its owned stores' shares; holding two shops in a zone can therefore give the team a majority of that zone's customers. The map has no two-store zones, and the per-team limit is two shops, so a literal monopoly is impossible here; the measurable target is majority or near-monopoly control. The pair also doubles shelf capacity there. The candidate bidder estimates marginal share using the engine's current ratings and expected rival ownership of unowned stores. This can still be valuable, but the stores compete for their own ratings and inventory, so the outcome needs a paired simulation.

- **Overlap / high population:** Zone 8 has population 664 and stores 12, 14, 34, 36. Pairs 12+34 and 34+36 each cover Zone 8 and two additional zones; their summed standalone store values are 556.25 and 542.00 respectively. Two of four stores is a 50% initial store share in Zone 8.
- **Small-zone control:** Zones 4 and 10 have populations 402 and 382 with three stores each. Owning two of three gives a 67% initial store share. Candidate pairs should also be scored by the value of their remaining zones.
- **Diversified control baseline:** Pair 15+34 covers zones 6, 7, 8, 14 without overlap; its summed standalone value is 552.75. Pair 26+35 was used by game 1's top team and has value 493.75.

## Candidate strategy variants

1. **`zone_share`** — after securing one qualifying store, allow a second store in an already covered zone. Score candidates by expected gain in the team's combined rating-weighted customer share, not just the individual store's standalone value.
2. **`population_control`** — prioritize zones with the largest population-weighted share gain from controlling two of their stores; test both Zone 8's 50% share and the 3-store zones' 67% share.
3. **`overlap_compound`** — prioritize a pair that shares one high-population zone while each store adds separate zones (e.g. 12+34); tune the overlap bonus and second-store bid cap.
4. **`diversified_value`** — control candidate with two high-value stores in disjoint zones (e.g. 15+34), following the pattern of the observed winner.

All variants retain the existing climber price/supply logic initially, so the first comparison isolates the auction portfolio decision. A later pricing pass can test a low early price to gain rating, then raise price as ratings stabilize; the logs don't reveal rivals' exact prices, so Kayus's 33–34 early / 38–41 late estimate remains a hypothesis, not a directly observed strategy.

## Evaluation protocol

- Use 20 teams, 500 playing ticks, 100,000 starting cash, the exact captured practice map, and the same simulator rule version for every candidate.
- Randomize team seats and use paired seeds across candidates. Keep the existing field fixed so candidate improvements are not measured against a weakened field.
- Screen each variant's three coarse parameter presets on the same 50 seeds. The separate `winner` reference gets 100 screening games. Tune only auction portfolio parameters (overlap/control bonus, first-store budget, second-store timing and bid cap); don't change the pricing/supply policy in this pass.
- Validate the selected candidate on 400 previously unused seeds. Report median and mean net worth, 95% paired interval versus `winner`, 25th percentile, store qualification, stores bought, revenue, and spend. Run a separate random-map check after the fixed-map winner is selected.
- Success means held-out median net worth at least 3.5M. If none reaches it, report the best median and gap; do not claim the target from training-seed results.
- The repository run policy requires all simulation and tuning execution through the Colab runner on a GPU runtime. No games or tests are run on this laptop.

## Scope boundary

Implementation will stay in Jerry-owned new files for the zone-control variants and evaluation. It will not modify Kayus's `live_styles.py`, `rival_styles.py`, or `real-field/*.py`. If a candidate wins, its settings and evidence can be handed to Kayus for integration.
