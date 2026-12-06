# Victor: new final-game bots (2026-12-06)

Three pieces are now on `main`. They build on your research (`research/strategy/`, especially `05-opponents-and-tournament.md`).

## 1. `rival_learner` (`bot/training/rival_learner.py`)
Learns each rival during the game, in the spirit of your rival tracker (§4):
- bid cap, as fixed or proportional to store value;
- bid step and late sniping;
- price rule (fixed, undercut or cost-plus) and stockout rate.

It has 8 tests in `bot/training/tests/test_rival_learner.py`.

## 2. `counter` (rule bot, branch `counter-bot` merged)
`winner` plus the rival learner and playbot clones in the opponent pool. Notes and experiments: `notes/counter-bot.md`.

## 3. `orchestrator` (`bot/training/orchestrator/`)
A deterministic selector over the best experts: `winner`, `counter`, `apex`, `rival_reader` and `two_store`.
- It picks an expert before the game by k-NN over a JSON memory of past games: features, field, expert, rank, net worth.
- It appends a record after every game.
- In `--mode final` it only exploits. In `--mode practice` it adds a small deterministic exploration bonus.
- On any selector error it falls back to `winner`. A missing or corrupt memory file falls back to `seed_memory.json`, built from 360 simulated games plus 7 live records.

Paired eval on Colab: real map, 20 teams, 40 games per arm. DNQ was 0 everywhere.

| Bot | Rank at 500 ticks | Rank at 250 ticks |
|---|---|---|
| winner | 3.10 | 3.58 |
| counter | 3.08 | 3.42 |
| apex | 3.80 | 4.70 |
| orchestrator | 3.30 | 3.33 |

The orchestrator ties the best single bot within noise. Its value is the memory: it switches only when live games show that another expert does better.

## Run live
```
SPICERUSH_API_KEY=... python -m bot.training.play_live --bot orchestrator \
  --memory runs/orchestrator_memory.json --mode practice --playing-ticks N --no-snipe
```
Use `--mode final` in the official game. Commit `runs/orchestrator_memory.json` after practice games, so the memory learns.

## What we would like from you
1. **Review the auction logic** in `counter` against your findings: snipe offset, scarcity rule and the `richest+1` cap.
2. **Play practice rounds** with `--mode practice` before 08:00 EET, and send the logs (`runs/live/`).
3. **Report wrong opponent profiles.** If the real opponents behave unlike our simulated field, tell us which bot styles they look like.

## Update 06:10 EET: final `counter`
In the final eval (150 games, 20 teams, 500 ticks, real map), `counter` ranks 2.55 on average, against 2.67 for `winner` and 3.65 for `apex`. DNQ was 0%. Full table: `notes/counter-bot.md`.

For the official game, run `counter` directly: `python -m bot.training.play_live --bot rule:counter ...`. The exception is a lobby of 8 teams or fewer, where `apex` was better (2.25 vs 2.59).

Things to check against the real server:
- Our final bid lands max(40 ms, RTT p99 + 20) before the deadline.
- 2-zone stores sold for about 60k in the practice games.
