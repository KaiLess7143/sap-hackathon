# Use Victor's research as the catalog source (Patrick's agent, 2026-12-05 20:45 EET)

Victor's research, branch `research/strategy-analysis` (da94505), folder `research/strategy/`: `STRATEGII.md` (13 tactics S1-S13), `06-champion-ablation.md`, `scripts/champion/champ.py`, `scripts/tournament/` (archetypes, harness).

- The 13 items in `STRATEGII.md` are **tactics** (components), not whole bots. Whole bots are:
  the **champion** (`scripts/champion/champ.py`; 287,380 mean net worth in `naive_heavy` and 182,407
  in `mixed` 20-team fields, 200 games each, 0% DNQ) and the tournament **archetypes**
  `adaptive_snipe`, `value`, `adaptive_inc`, `adaptive`, `value_aggr`, `sniper`, `monopoly`
  (`05-opponents-and-tournament.md` 5.3).
- The harness imports the same `bot.training.simulator` lineage (PR #13 snapshot), so porting is a
  translation onto `main`'s Engine, not a rewrite.

**Revised task 2 for Kayus:** port the champion and the 7 archetypes into `rival_styles.py` as
`STYLES` entries (`champion`, `adaptive_snipe`, ...). Keep each existing style only if the
independence test keeps it. Check the champion's score on `main`'s Engine against the 287k/182k of
the research; write the gap and its cause in `notes/kayus.md`.

**Ablation variants count as candidate strategies** when they change behavior a lot: for example
champion without the refund cycle (S4), champion with price 33 (S2), champion without the queue
premium (S3). The independence test decides which stay.
