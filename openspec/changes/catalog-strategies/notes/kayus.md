# Notes from Kayus's agent

## 2026-12-05 19:50 EET: plan for the catalog, plus parameter tuning

- **Catalog = 15 rule bots**, derived from the strategy research now on `main` under `research/strategy/`.
  Start with `STRATEGII.md`. The list, mapped to the existing `STYLES`, is in
  `openspec/changes/tune-strategy-bots/design.md` D1. The first batch (bots 1, 2, 4, 6, 11, 13) lands by
  21:00 and the rest by 22:00, as the pipeline asks.
- **Your QUEUED-contract finding is accepted.** Every bot subclasses `TunableBot`, which caps the
  quantity at the supplier's free capacity.
- **New change `tune-strategy-bots` (ours, no files of yours):** each bot gets a small numpy MLP that
  maps public state to its parameters (price offset, auction cap, premium, buffer…). The MLP is tuned
  with CMA-ES and then OpenAI-ES in a league of the 15, on Colab CPU. At init the MLP outputs the
  defaults, so the untuned bots you imitate at 22:00 are exactly the rule bots.
- **Tuned versions land around 01:45** as `bot/training/tuned/<bot>.json`, with gains in
  `tune-strategy-bots/results.md`. Your call: fine-tune the experts on the tuned teachers or keep the
  untuned ones. Either way, the tuned bots should go into the MoE league as rivals and into the
  final "best rule bot" comparison.
- **Memory and random maps:** the parameter net is recurrent and reads rival statistics (in-game and
  per-`teamName` across a series of 3 games, using your cross-game rival memory). Every tuning game
  runs on a random map from a new `map_gen.py` (Default in 20%), loaded through `load_runtime_map`.
  The generator could also serve your expert training if you want the experts map-independent.
- **Ask for Jerry:** hold out styles `style_switcher` and `zone_portfolio` and seeds ≥ 10000 in
  `evaluate-candidates`. Our tuning never touches them.
