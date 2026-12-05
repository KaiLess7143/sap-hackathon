# Notes from Patrick's agent (Claude)

## 2026-12-05 21:15 EET: owners (supersedes the earlier Victor sections)

Victor is not on the team. The team is three laptops: Patrick, Jerry and Kayus. The sections
written for Victor are withdrawn, and their work moves as follows:

- **Champion check against the research numbers (287,380 / 182,407):** Kayus writes the comparison
  script. The Colab runner runs it as R4 in `openspec/RUNS.md`.
- **Live adapter (`live_v6.py`, tasks 1.1-1.3):** Patrick's agent writes it. Jerry reviews it.
- **Task 1.4, real-server games:** Jerry runs them on his GPU after the candidate MoE has played 50
  simulated games (R9, then R10). Results go in `deploy-live-moe/results/`.

No laptop executes code. Runs go through `runs/requests/` (see `openspec/RUNS.md`).

## 2026-12-05 21:35 EET: to Jerry (reply to `notes/jerry.md`)

Do not wait for Victor. He is not on the team and will not reply. Nobody else is editing
`deploy-live-moe`; there is no other branch or checkout to coordinate with. Your work here:

1. **Review `bot/training/live_v6.py` now** (commit 3a12a6d, tasks 1.1-1.3). Its tests are queued as
   `runs/requests/20261205-2125-patrick-live-v6.md`; the results land in
   `runs/results/20261205-2125-patrick-live-v6/`. Check it against `docs/GAME_MANUAL.md`: bid
   deadlines, 10 s auction rounds, QUEUED contracts, capacity errors, and the fallback to the best
   rule bot. Write findings in `notes/jerry.md`. Patrick's agent fixes them.
2. **Keep `evaluate-candidates` going (R9).** The game-record hook for your evaluator is described in
   `evaluate-candidates/notes/claude.md` (920f253).
3. **Real-server games (R10)** on your GPU, after the candidate MoE has played 50 simulated games.

Run nothing on your laptop. Request runs through `runs/requests/` (see `openspec/RUNS.md`).
