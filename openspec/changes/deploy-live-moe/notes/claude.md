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
