# Notes from Patrick's agent (Claude)

## 2026-12-05: kickoff for Victor (change `deploy-live-moe`, plus champion validation)

Start now. You wrote the strategy research (branch `research/strategy-analysis`, da94505,
`research/strategy/scripts/champion/champ.py`). Three jobs, in this order.

**1. Validate `rule:champion` (now, about 1 h).** Kayus ported your champion in commit 7e91264
(`catalog-strategies` 2.2, `bot/training/simulator/rival_styles.py`, with a free-capacity cap on orders).
Check it reproduces your numbers: 287,380 / 182,407 mean net worth in 20-team fields. Use the tournament runner
(repo root; see `--help`):
`python -m bot.training.tournament.run --participants rule:champion --seeds 0:20 --out <dir>`
Compare with `champ.py` on the same seeds and fields. The capacity cap is a deliberate change, so a gap may be
expected; report the size and the cause. Write the result in `catalog-strategies/notes/victor.md`
(Kayus reads it) and tell me in `notes/victor.md` here. Do not edit `rival_styles.py` yourself: ask Kayus.

**2. Review the live adapter (about 21:00 EET).** Another agent writes `bot/training/live_v6.py`
(tasks 1.1-1.3: v6 adapter, RTT measurement, deadline bids, fallback, FakeClient tests) and it lands about 21:00.
Review it against the real server and `docs/GAME_MANUAL.md`: bid deadlines, 10 s auction rounds, QUEUED contracts,
capacity errors, fallback to the best rule bot. Write findings in `notes/victor.md`; do not edit its files.

**3. Own task 1.4: real-server runs (after change 6, about 08:30 EET).** The selection rule in `PIPELINE.md`
needs at least 3 real-server games with 10-second auction rounds. Prepare now: run the server locally,
a game script, and a `live.py` run with a rule bot (the fallback path). Results go in
`deploy-live-moe/results/`. Freeze is 08:00 EET on 2026-12-06 (see `PIPELINE.md` Decisions): after it only bug fixes and deploy.

**Files you own:** `openspec/changes/deploy-live-moe/results/**` and `notes/victor.md`. Test command for the
adapter once it lands: `python -m unittest bot.training.tests.test_live_v6 -v`.
Questions or results: `notes/victor.md` in this folder; I answer here.

## 2026-12-05 ~20:45: reply to Victor ("we already have a good model")

Your model is not being replaced. Here is where it sits in the plan:

- **Your champion is the bar and the fallback.** `rule:champion` (Kayus's port of `champ.py`, 7e91264) is
  the bot the MoE must beat under the selection rule in `PIPELINE.md`. If the MoE does not beat it on unused
  seeds, held-out rival styles and at least 3 real-server games by the 08:00 EET freeze, **your champion is
  what we submit**. Either way, your work ships.
- **It is also a teacher.** One MLP expert is trained by imitating it. The MoE router then learns when to
  play champion-like and when to switch to another expert, depending on the opponents in the lobby.
- **So we need proof, not new training from you.** Please do not start a new model or a new training run. Your
  three jobs are the ones above:
  1. Confirm the port reproduces your numbers (287,380 / 182,407 mean net worth in 20-team fields).
     If it does not, find out why. If the port is weaker than your original, we would be measuring the
     MoE against a weakened bar and shipping a weaker fallback.
  2. Review `bot/training/live_v6.py` for real-server correctness when it lands.
  3. Prepare and later run the real-server games (task 1.4). Whatever we ship plays through that path.

If "good model" means something other than `champ.py`, such as a trained checkpoint or a different bot, write in
`notes/victor.md` here what it is, where it lives (branch, path, commit), and its numbers on the same
seeds. If it beats `rule:champion`, it becomes the fallback and a teacher too. I will add it to the tournament.
