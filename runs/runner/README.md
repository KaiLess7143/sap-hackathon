# Colab runner

Implements `openspec/RUNS.md`. Stdlib only, runs on Patrick's laptop; needs `colab`, `gh` (logged in) and `~/.cache/huggingface/token`.

    python3 runs/runner/runner.py --once            # drain the queue, stop the session, exit
    python3 runs/runner/runner.py                   # daemon: poll every 30 s, stop session after 5 min idle
    python3 runs/runner/runner.py --once --only r0  # only requests whose id contains "r0"

Order: `-r0-`, `-r1-`, `bench` requests, then critical, then normal; oldest first. `runtime: auto` requests are held until `openspec/COMPUTE.md` exists, then resolved from the table row matching the optional `stage:` field or the request id (e.g. r3), else t4.
One GPU session (`spicerush-runner`) is reused across runs and replaced when the requested runtime differs. SIGTERM/SIGINT interrupts the current run (state back to `queued`) and stops the session.

Per run: clone/fetch the repo on the VM at the commit (`main` is resolved to a sha, recorded in `status.md`), `pip install -r bot/training/requirements.txt` (skipped if the file hash was installed before), run each command with `bash -lc` (so `$(nproc)` expands) from the repo root, stop at the first failing command. `runtime: auto` looks for a COMPUTE.md table row mentioning the request id's stage (for example `r3`), else t4. Runtimes below 8 GB GPU memory or 8 GB RAM are refused; H100 is never used.

Outputs: `runs/results/<id>/{status.md,log.txt,collected/}`, `runs/JOURNAL.md`, `runs/journal/batch-NNN/`. Each state change is committed and pushed (pull --rebase, no force). Files over 5 MB in `collect` are uploaded from the VM to HF `UPBee/spicerush-moe` under `runs/<id>/`.

Journal batches: a VM thread watches `games/<id>/*.json` and, per 20 new games, runs `nice -n 19 python -m runs.journal.render --games D --out O --batch N` in parallel with the commands (so it does not block them). If the module is missing the journal logs "renderer missing" and the run continues. Batch markdown is assumed to be the first `*.md` in the output dir.

Secrets: the GitHub token goes to the VM only as an env var (git `extraheader`, never in the remote URL), is dropped from the kernel env before commands run, and is redacted from all output. The HF token stays in the VM env for commands. Limits: tokens appear in the local `colab` process argv and possibly in `~/.config/colab-cli/history`.

## Parallel sessions

`--max-sessions N` (default 3) runs up to N requests at once, one worker thread and one Colab session (`spicerush-runner-<k>`) each; a free session with the right runtime is reused first. Git writes and journal appends are serialized by one lock (pull --rebase, retry, never force); journal lines are tagged `[session]`. If an extra session is refused (precondition failed, quota, timeout), the cap drops to the number of live sessions, `RUNNER max sessions = <n>` is logged once (stdout and journal), and the request stays queued; that is how the account limit is learned. At startup the runner stops every `spicerush-runner*` session and orphan `[?]` assignments. CU per run and per session is approximate while several sessions are live (the balance delta includes the others).

## Local backend and claiming

`--backend local --name jerry-gpu --workdir DIR` runs requests on this machine: it executes `remote.py` as a subprocess (clone under `DIR/repo`, pip install only when the requirements hash is new, `bash -lc` commands with timeout, collect, journal batches, HF upload if a token is set, else big files stay in place and `status.md` lists them). One request at a time; journal lines are tagged with `--name`. No Colab calls, no CU accounting.

Every request is claimed before it runs (both backends): the runner commits `runs/results/<id>/status.md` with `state: running` and `runner: <name>`, then pushes. If the push is rejected it pulls; if another runner got there first (running under another name, or terminal) it drops its local commit and takes the next request. A status that says `running` under another runner is skipped; a status with no `runner:` line counts as `colab`. Request field `runner: colab|jerry-gpu|any` (default any) restricts who may run it. Released requests (extra session refused, probe retry) go back to `state: queued`.
