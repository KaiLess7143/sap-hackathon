# sap-hackathon

Repo for the SAP hackathon (HackItAll). This is where our team writes the autonomous bot that competes in **SpiceRush** — see that repo for the full game rules and server: https://github.com/KaiLess7143/SpiceRush

## Workflow — read this before writing any code

**Nobody commits directly to `main`.** Not a human, not an AI coding agent. `main` only receives changes through a reviewed and merged pull request.

### Steps every agent (human or AI) follows before writing code

1. Make sure `main` is up to date:
   ```bash
   git checkout main
   git pull
   ```
2. Create a new branch from `main` **before** touching any file:
   ```bash
   git checkout -b <branch-name>
   ```
3. Only now write/edit code on that branch.
4. Commit in small, focused commits with clear messages.
5. Push the branch and open a pull request into `main`:
   ```bash
   git push -u origin <branch-name>
   gh pr create
   ```
6. Wait for review/merge. Do not merge your own PR unless the team has agreed otherwise.

### Branch naming

Use a prefix that says who/what, so branches are easy to tell apart when several agents work in parallel:

- `bot/<area>` — e.g. `bot/auction-strategy`, `bot/pricing-engine`, `bot/supply-contracts`
- `fix/<short-description>` — bug fixes
- `chore/<short-description>` — tooling, CI, docs

Keep branch names short, lowercase, dash-separated, in English.

### Rules of thumb

- One branch = one logical change. Don't mix unrelated work in the same branch/PR.
- Rebase or merge `main` into your branch before opening a PR if `main` has moved on.
- Never force-push a shared branch without warning the team.
- If an agent is working autonomously (no human watching in real time), it must still open a PR — it never merges straight to `main` on its own.

## Project structure (to be filled in as the bot takes shape)

- `bot/` — the autonomous bot's source code (client for SpiceRush's REST + SSE API, auction/supply/pricing strategy)
- `docs/` — notes on strategy, test results, game analysis

## Related

- Game server, rules and reference bot: https://github.com/KaiLess7143/SpiceRush
