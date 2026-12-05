# Handoff: SpiceRush (SAP HackITall), 2026-12-06 ~00:00 EET

Patrick's orchestrating agent wrote this for the next agent (agy). Read `AGENTS.md` first.

## Goal and deadline
- Ship the best possible bot for the official game. Freeze at **08:00 EET**, deadline about 11:00 EET (2026-12-06).
- Fallback if nothing better is ready: the deterministic rule bots (`champion` / `two_store` / `rival_reader`), run live with the fixes below.
- Team: Patrick (user), Kaius (repo name "Kayus"), Jerry. Victor is outside the pipeline, but the user said he will send simulation logs.

## Repo and paths
- Main repo: `KaiLess7143/sap-hackathon` (branch `main`). Working clone: `/tmp/claude-1000/s/558095640590/scratchpad/sap-hackathon`. It is in tmpfs and may vanish; re-clone if missing.
- **Durable** local files (survive a restart):
  - `tools/pydeps/`: numpy 2.1.3 (aarch64) and PyYAML, as unpacked wheels. The box is **aarch64**; there is no pip and no torch. Use `PYTHONPATH=/workspace/work/AI/SAP-hackitall/tools/pydeps python3 ...`.
  - `tools/start_round.sh`: live launcher with preflight checks.
  - `tools/teams.txt`: lines `bot|Team Name|key`. **Secret, never commit.**
  - `tools/live.env`: SERVER, KEY17, KEY18. **Secret.**
  - `tools/moerule-save/labels.npz`: 160 counterfactual router labels (`gains` 160x14).
- Live game logs: `runs/live/<UTC>-<bot>-<team>/`, with `http.jsonl`, `events.jsonl`, `decisions.jsonl`, `errors.log`, `summary.md` and `stdout.log`. **Commit all logs after every game** (the user's rule).

## Live server
- `https://sap-hackathon-2026.durlea.com`. It is the host root: no `/api` prefix. Auth is the `X-Api-Key` header. Paths: `/teams/me`, `/game/state`, `/leaderboard`, `/stream` (SSE).
- Cloudflare blocks Python-urllib, so a browser `User-Agent` is required. `live.py` already sends one.
- Real game: 20 teams, 40 stores, 14 zones (some stores span 2 zones), 10 s auction rounds, max 2 stores, 100,000 start, about 1 tick/s, **500 playing ticks** in practice. The official game may differ. The server does not publish `playingTicks`, so ask the organizers and pass `TICKS`.

## How to run a live round
1. Put one line per team in `tools/teams.txt` (`sniper|Sniper|teamNN-xxxxx`). Bots: any key of `STYLES` in `bot/training/simulator/rival_styles.py`.
2. Preflight: `DRY_RUN=1 bash tools/start_round.sh`. It checks imports, the `--no-snipe` flag, that each key maps to its team, and the game phase.
3. Start while the game is in LOBBY: `bash tools/start_round.sh`. Each bot runs `play_live` with `--playing-ticks $TICKS` (default 500), `--no-snipe` and `--avoid-teams` (all our teams), under a watchdog loop: restart on crash, log dirs `-r1`, `-r2`, ...
4. Monitor: `tail -F runs/live/<stamp>-*/stdout.log | grep -E "done outcome|Traceback|crashed"`.
5. After the end: `git add runs/live/<stamp>-* && git commit && git push`.

## Status now
- **Game 2 is running**: 5 bots on the practice game, started 23:39 EET, logs in `runs/live/20261205T213924Z-*` (plus `-r1`). The bots are `sniper`→Sniper, `queue_jumper`→Q Jumper, `rival_reader`→Rival Leader, `bargain_hunter`→Echipa 13, `champion`→Echipa 14. Finished 00:06 EET; logs and analyses committed.
- Game 1: our two bots finished 19th and 20th. Logs are committed (`6a24057`). Post-mortem: `runs/live/game1-postmortem.md`.
- **Top-teams analysis**: `runs/live/top-teams-analysis.md` (not committed yet). Key rules, ranked:
  1. Keep stock at or above demand (×1.15) every tick, sign each contract once for the max duration, never cancel. Ratings then climb 3.2→4.7 and revenue per tick rises. Ours fell to 1.2–2.1 from stockouts.
  2. Bid only on 2-zone stores with value ≥240 (value = Σ zone population / stores in zone). Cap the bid at about 55k.
  3. Buy the second store (also 2-zone) in later rounds (index ≥20), cheaply. Pay at most about 10k for a 1-zone store.
  4. The two stores must not share zones.
  - `rival_reader` was our only bot that kept its rating (3.5): 2.4× Sniper's revenue.
- Live fixes on main: `753b050`, `ee058a3` (real rule bot on the 40-store map, auction cap no longer 1, supply ×1.15), `92fec28` (`--no-snipe` / `--avoid-teams`), `19fc5ae` (KeyError fix for an auction leader missing from the roster).
- **Colab runner is STOPPED** (the user ordered the training loop stopped). Start it again with `nohup setsid python3 -u runs/runner/runner.py --max-sessions 1 --name colab >> <log> 2>&1 &` from a clone. It handles one T4 at a time. The MoE-rule training request is parked in `runs/requests/parked/`.
- **MoE over rule bots** (`bot/training/moe_rule/`, `328db3d`): an attention router picks 1 of 14 rule experts per segment of max(10, T//20) ticks. It takes horizon features (`log(T)/log(1000)`, tick/T, remaining/T). For live use, the weights are exported to `.npz` with a numpy forward: `play_live --bot moe-rule:<npz>`. It is untrained; the labels are skewed (70% `queue_jumper`).
- **NN experts (R5)** are paused. BC reaches only 0.48 of its teacher, and the V6 action-wrapper ceiling was 0.73. Bid conversion was fixed in `4293a4d`, but it has not run yet.
- Kaius and Jerry are running local best-bot-per-game-length searches (50/100/250/500 ticks). See `openspec/changes/catalog-strategies/notes/kayus.md`.

## Next steps (proposed to the user, waiting for a "yes")
1. **`top_copy` rule bot**: start from `rival_reader` and implement rules 1–4 above. Test it in the simulator against champion/rival_reader at 500 ticks. Play it in the next live round.
2. **Hand-written router weights**: features (store zones/value, rating, stock vs demand, tick/T) → a linear softmax head with hand-set weights that reproduces the rules, then PPO fine-tuning with a KL term to the rules on the Colab T4.
3. When Victor's logs arrive: train the decision model (which expert is best) from them.

## Rules
- Commits are by the user: **no Co-Authored-By or Claude attribution lines**. Use pull --rebase and never force-push.
- Never print or commit keys or tokens (HF token in `~/.cache/huggingface`, gh token via env only).
- The Bash dir-jail hook rejects `../`, so use absolute paths.
- Heavy training goes to Colab (T4, the cheapest GPU that fits); light live play and stdlib/numpy tests run locally.
- The user is near the usage limit: keep replies short.
