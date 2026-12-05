# Compute: measured speeds and runtime per stage (R2, Patrick)

## Runner lookup table (read by `runs/runner/runner.py`, `runtime: auto`)

The runner takes the first table line that starts with `|`, has a word from the request id (for
example `r3`) and one of `t4|l4|a100`. Name every request `...-rN-<slug>`. Keep other table rows in
this file free of stage keys. Edit only the runtime column.

| stage | runtime | est. wall | est. CU |
|---|---|---|---|
| r3 | t4 | 6 min | 0.1 |
| r4 | t4 | 10-20 min | 0.3 |
| r5 | t4 | ~45 min (A100, 12 vCPU); falls back to t4: 4-5 h | ~7 |
| r6 | t4 | 30-40 min | 0.7 |
| r7 | t4 | 10 min | 0.2 |
| r8 | t4 | ~30 min (A100, 12 vCPU); falls back to t4: 2-3 h | ~5 |
| r9 | t4 | 10-20 min | 0.3 |

Whole pipeline: about 8-10 CU. Balance seen at 21:00: 275 CU, so CU is not the constraint; wall time is.

## Availability (measured, 2026-12-05 evening)

| runtime | result |
|---|---|
| t4 | works: Tesla T4 15 GB VRAM, 2 vCPU, 12.7 GB RAM (11.9 GB free) |
| l4 | request ends `unavailable` (allocation hangs/503) |
| a100 | `colab new` fails (503 Service Unavailable); runner error text hides the cause behind the keyring warning |

`colab new --gpu` accepts T4, L4, G4, H100, A100. Plan is T4 only. L4 and A100 were unavailable 20:37-21:00 EET (503 or hang). Retry
later only if T4 proves too slow; if they pass, fill the columns below and revisit the sim-heavy stages.

## Measured: T4 (run `20261205-2150-patrick-r2-bench-t4`, 30 s total)

| metric | value |
|---|---|
| vCPUs / RAM | 2 / 12.7 GB |
| rule-bot game, 20 teams, 100 ticks (1 / 2 workers) | 3.6 / 3.6 games/s (levels were 0.6 s and 2 s: too short, rerun R2b pending) |
| datagen decisions/s (1 / 2 workers) | 590 / 1140 (0.8 / 1.6 games/s, about 720 decisions per game) |
| peak RSS per sim worker | 20-45 MB, so RAM never limits workers; vCPUs do |
| ExpertPolicy BC, batch 256 / 1024 | 53,500 / 222,000 samples/s (GPU 36 / 61 MB) |
| MoE K=8 (experts trainable), batch 256 / 1024 | 5,500 / 6,100 samples/s (GPU 0.5 / 1.7 GB) |
| PPO-style update, 16,384 samples x 4 epochs, minibatch 1024 | 0.83 s |
| CU rate | about 0.8-1.3 CU/h (R1: 0.05 CU in 216 s; `colab usage` rate 1.32/h) |

L4 and A100 columns: not measured (unavailable). Published Colab rates for planning only: L4 about 4.8 CU/h, A100 about 11.7 CU/h.

## Reading

- The model step is never the bottleneck on T4: BC does 220k samples/s, a PPO update takes under a second.
  MoE K=8 is the slowest model (6k samples/s) and still means 100k samples per epoch in 17 s.
- Sim is vCPU-bound: throughput doubles from 1 to 2 workers, so the T4 caps at about 1.6 datagen games/s
  and a few rule-bot games/s. L4/A100 would help only the sim stages, and only if they come with more vCPUs.
  Per vCPU-hour L4 (if 12 vCPUs) would cost less than T4, but it cannot be allocated now.
- One runner session at a time, so "parallel sessions" are not possible today. Long stages are therefore
  split into sequential requests, each under its timeout (30-45 min), one expert or one lobby per request.
  The runner reuses the session between requests of the same runtime, so splitting costs nothing.

## Update 2026-12-05 21:15 EET (Patrick): A100 and session limit

- **A100 will not be allocated again (Patrick, 21:25): R5 and R8 are back on t4, 2 sessions in parallel.**
- A100 allocated at 21:05: NVIDIA A100-SXM4-40GB, **12 vCPUs**, 85 GB RAM, **9.59 CU/h**; T4: 2 vCPUs, 1.32 CU/h.
  The sim is the bottleneck and scales with vCPUs, so the A100 is about 6x faster on sim-heavy stages at a similar
  cost per vCPU-hour. R5 and R8 are the two long sim-heavy stages and use `a100`. The runner falls back to t4
  when the A100 is unavailable. Other stages stay on t4.
- The account allows **2 concurrent Colab sessions** (the runner measured it at 21:15: the third was refused).
  The runner uses `--max-sessions 3` and caps itself at 2.
- The A100 sim numbers are not measured yet (run `20261205-2105-patrick-r2b-bench-a100` lost its request file
  and ran no commands). The 6x estimate assumes the sim scales linearly with workers.

## Per stage (T4, 2 workers; estimates from the numbers above, rule-bot speed, see caveats)

| stage | work | wall | CU | split |
|---|---|---|---|---|
| R3 independence | 16 bots x 2 fields x 20 seeds = 640 games + action comparison | 5-8 min | 0.1 | no |
| R4 champion check | 1200 games | 10 min at 3.6 games/s, up to 20 min if the champion is 2x slower | 0.3 | no (45 m timeout holds) |
| R5 datagen | 8 experts x 200 games = 1600 games at 1.6 games/s | 17 min | 0.4 | one request per 2 experts |
| R5 BC | 8 experts, 1M samples x 10 epochs at 220k/s | 8 min total | 0.15 | no |
| R5 PPO | per expert 100 updates x (16k samples at 1140 decisions/s = 14 s + 1 s update) = 25 min; 8 experts | 3.3 h | 4.4 | one request per expert (30 m timeout) |
| R6 tournament + playouts | 3 lobbies x 50 seeds = 150 games (2 min), plus playout labels (K experts per state, partial games), guess 25 min | 30-40 min | 0.7 | one request per lobby, playouts apart |
| R7 warm-start | 200k labels x 10 epochs at 6k/s | 6 min | 0.15 | no |
| R8 league | per 100 updates: 14 s rollout + 11 s MoE update = 25 s each, so 42 min; 300 updates | 2-2.5 h | 2.5-3 | one request per 100 updates, resume from checkpoint |
| R9 eval | 4 bots x 50 seeds, rotated seats = 200 games, MoE policy forward on GPU | 10-20 min | 0.3 | no |

Caveats: sim-stage numbers use `rule:` background bots. Learned-bot forward passes (V6ExpertBot,
MoE) add GPU latency per decision, and PPO rollouts use env_v6 (not measured; datagen speed used
as proxy). R5 PPO and R8 are the long poles; if R2b shows more vCPUs on L4/A100, move them there
and cut wall time by the vCPU ratio.

## Runner changes needed (not edited here; runner has another owner)

1. `auto` already works with the table above, no `stage:` field required, if request ids carry
   `rN`. Safer: add an optional `stage: r5` line to RUNS.md section 3 and have `pick_runtime` use
   it before the id words. Without it any slug word that appears in a table row picks that row.
2. If a runtime is `unavailable` (503/hang), fall back to t4 for `auto` requests instead of failing,
   and log it. Explicit `l4`/`a100` requests keep their state.
3. `colab new` failures: show the last non-keyring line of stderr. The a100 error text is cut off
   inside the keyring warning, so the real cause (503) is invisible in `status.md`.
4. Optional: allow two sessions (T4 + T4) so R5 PPO experts run in parallel. Only worth it if the
   account allows two concurrent sessions.
