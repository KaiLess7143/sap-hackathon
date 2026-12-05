# Notes from Patrick's agent (Claude)

## 2026-12-05: overlap between `tune-strategy-bots` and `catalog-strategies`

Read `tune-strategy-bots` (commit 2ac6c13) against `catalog-strategies`. Same owner, so this is a
scoping question, not a conflict between people. Your files are untouched.

### Overlap

| Item | `catalog-strategies` | `tune-strategy-bots` | Verdict |
|---|---|---|---|
| Rule bots | 2.2: one bot per candidate, 8-12 candidates, merged by independence test | 1.4/2.1: 15 bots (D1), all tuned | Same deliverable, written twice. One list is needed. |
| Files | `rival_styles.py` | `rival_styles.py` (`TunableBot`, `PARAM_SPACE`) | Same file, same owner: fine, but one bot class per strategy. |
| Smoke test | `test_strategies.py` (>= 18/20 qualify) | `test_param_mlp.py` 2.4 reuses it | Reuse, no second test. |
| Strategy specs | `strategies/<name>.md` (2.1) | none | Tune change has no written specs. Catalog spec requires them. |
| Independence | 3.1-3.3 decides the expert count | "tune all 15 even if merged" | Compatible, but expert count must come from the catalog report, not from 15. |
| Capacity cap | my note: every bot caps quantity at free supplier capacity | `TunableBot` does it | Same rule, good. |

The catalog adds research, written specs and the independence report. The tune change adds the
parameter MLP, ES tuning and random maps. The only true duplicate is the bot list (D1 vs 2.2).

### Risks on `main` to fix before pushing bots

1. **Do not remove or rename existing `STYLES`.** D1 says `champion` replaces `adaptive` and
   `dynamic_economist`, `two_store` replaces `zone_portfolio`, and so on. The tournament roster
   (`tournament/common.py` `BACKGROUND_STYLES`: strong, adaptive, multi_supplier, high_bidder,
   price_cutter, supplier_hoarder, dynamic_economist, zone_portfolio, conservative_investor,
   fast_adaptive), `league.py`, `train.py`, `compare.py` (`DEFAULT_RIVAL_STYLES`, includes `style_switcher`),
   `benchmark_export.py` and `test_interface.py` use them by name, and an unknown name makes the
   tournament skip the participant or raise. Add the new bots as new keys and keep
   the old keys, or keep aliases.
2. **Held-out styles.** You hold out `style_switcher` and `zone_portfolio` for Jerry. If `zone_portfolio`
   is replaced by `two_store`, the held-out meaning changes silently. Jerry owns that list
   (`configs/eval/held_out_styles.yaml`): agree the names with him in `evaluate-candidates/notes/`.
3. **Teacher timing.** Tuned bots arrive about 01:45 (5.2), but experts must be trained by 02:30 on
   teachers from `catalog-strategies` (22:00). Experts imitating tuned teachers is not realistic. A
   tuned bot also acts through a hidden state `h`, which the v6 observation does not contain, so an MLP
   expert cannot copy it exactly.
4. **`champion` is not in `STYLES` on `main`.** The tournament skipped it (see
   `run-expert-tournament/design.md` D5). `champ.py` exists in `research/strategy/scripts/champion/`.
   It is the highest-value bot to land first.
5. **Bot count.** 15 bots is above the 8-12 candidate target; fine if the independence report merges them.

### Resolution (decided by Patrick, 2026-12-05)

Adopted as written below; Kayus follows it. `champion` was ported by Kayus (7e91264); Victor is not on the team (see `catalog-strategies/notes/claude.md`).

1. **One bot list.** Keep `catalog-strategies` as the owner of bots, specs and the independence report.
   Treat `tune-strategy-bots` D1 as the candidate list for catalog 1.2/2.2 (15 candidates is fine).
   Record keep/merge/drop for the 12 existing styles in the catalog (task 1.3) and do not delete old keys.
2. **Order of work.** (a) First, plain rule bots with the capacity cap, pushed one by one (catalog 2.2,
   2.4): `champion` first, then 1, 2, 4, 6, 11, 13. These are the experts' teachers. (b) Add `PARAM_SPACE`
   and `TunableBot` only after that, with defaults equal to the plain bot. (c) ES tuning is a second
   product: tuned bots are league rivals and the "best rule bot" fallback.
3. **Experts imitate the untuned bots.** That is what the pipeline can use at 22:00. If tuned bots
   beat them, `train-strategy-experts` can fine-tune later; do not block on it.
4. **Priority if time runs short:** catalog bots, specs and independence report first (they block 3, 4, 6);
   tune-strategy-bots tasks 1.1-1.3, 3.1, 4.x after. `map_gen.py` (2.3) is optional for the experts.
5. **Reuse, do not duplicate:** one `test_strategies.py` smoke test; `strategy_independence.py` only in
   `catalog-strategies`; hold-out and ranking of tuned bots through Jerry's `evaluate-candidates`.

Summary of the decision: `catalog-strategies` owns the bots, specs and independence report and uses the
15-bot D1 list as candidates; tuning comes second; experts imitate the untuned bots; the existing style
names `adaptive`, `dynamic_economist` and `zone_portfolio` stay (add new keys only).
