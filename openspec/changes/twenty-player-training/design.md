# Design

## Context

The official map has 24 stores. The current fixed observation has 15 rival slots and a trailing seven-supplier summary. The policy's first linear layer depends on observation width. V4 checkpoints use the same map and action heads but cannot be loaded by an observation with 19 rival slots. Existing ten-player results and checkpoints remain historical baselines.

## Goals / Non-Goals

**Goals:** Run 20-player training and fair held-out tournaments, preserve an explicit path from the best V4 actor, and make qualification visible.

**Non-Goals:** Change the official map, auction rules, or the two-store action limit; reinterpret earlier ten-player scores as 20-player results.

## Decisions

1. Increase rival slots from 15 to 19 and bump the observation version. The public memory encoder already pads slots and uses stable team IDs. Direct loading rejects V4 checkpoints so a missing rival cannot be silently ignored.
2. Transfer a V4 policy by copying all unchanged weights. Expand only the first encoder weight matrix: copy the prefix before rival/supplier summaries, copy the old 15 rival summaries into their original positions, set the four added rival slots to zero, and move the trailing supplier weights to the new suffix. Initialize a fresh optimizer and reset the update counter. A unit test compares V4 predictions to V5 predictions for the same ten-player state with padded rivals.
3. Use a new 20-player config with 19 opponents and a separate checkpoint directory. Begin with the transferred V4 actor, then collect expert demonstrations for an independent imitation candidate. Keep the 300-unit no-store penalty, which equals 300,000 net-worth points at reward scale 1,000.
4. Require 19 opponents in the strategic comparison CLI, rotate seats on fixed seeds, and report score standard deviation, rank, and qualification. Technical unit fixtures may use fewer teams.
5. Run direct rule strategies as baselines, then compare transferred/finetuned and fresh imitation policies on at least 50 held-out seeds. Select only qualified candidates for official-server practice. A single official game is a smoke test, not a statistical result.

## Risks / Trade-offs

- **24 stores for 20 teams:** Some rivals may buy two stores, making qualification difficult. Measure it separately and favor an early, legal first-store bid when capacity is scarce.
- **Transferred new slots start neutral:** V4 behavior is preserved at migration, but the actor initially ignores four rivals. Twenty-player fine-tuning must learn their signals; compare against fresh imitation.
- **Long CPU simulation:** Use intermediate checkpoints and small screening sets, then 50 new seeds for final comparison. GPU accelerates optimization but not the simulator's auction/playing loops.
- **Old checkpoints after version bump:** Keep V4 files and commit IDs recorded; ordinary V5 tools reject them. The transfer utility is the only supported bridge.

## Migration Plan

Finish and record the 10-player checkpoint comparison; bump the observation version; validate the transfer; create and run 20-player configs; select by held-out store qualification and net worth; run a 20-player local official-server match. Restore the V4 commit for a historical rerun if needed, without weakening V5 compatibility checks.
