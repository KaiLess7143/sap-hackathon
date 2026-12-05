# Evaluare locală — 20 de jocuri cu agenții existenți

**Data și ora:** 2026-12-05 21:04 (Europe/Bucharest)  
**Branch:** `codex/20-game-all-bot-eval`  
**Rezultat detaliat:** [raportul complet](benchmark/local-20-game-all-bots-2026-12-05/report.md)

## Ce am rulat

- 20 de jocuri complete, câte 20 de echipe și 200 de tickuri per joc.
- Toți cei 29 de boți rule-based înregistrați în `STYLES`; rosterul s-a rotit pentru ca fiecare să apară în 13 sau 14 jocuri.
- Seed-uri `20261205`–`20261224`, sold inițial de 100.000 și 4 workers locali.
- Simularea s-a terminat în 3,2 secunde. GTX 1050 Ti și CUDA erau disponibile, dar logica acestor boți rule-based rulează pe CPU.
- Nu am schimbat implementările, setările sau parametrii agenților. În repository nu am găsit checkpointuri PPO/expert locale; acest clasament acoperă cele 29 de strategii rule-based disponibile.

## Primele rezultate

| Rang după averea netă medie | Bot | Jocuri | Avere netă medie | Cash mediu | Rang mediu | Victorii | Calificări |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | bigzone_fighter | 14 | 638.253 | 627.163 | 1,50 | 9 | 14/14 |
| 2 | rival_reader | 14 | 480.356 | 475.397 | 3,57 | 4 | 14/14 |
| 3 | bargain_hunter | 14 | 427.273 | 423.124 | 4,57 | 1 | 14/14 |
| 4 | queue_jumper | 14 | 412.604 | 410.181 | 5,07 | 3 | 14/14 |
| 5 | sniper | 14 | 394.588 | 390.434 | 6,00 | 1 | 14/14 |

Toți cei 29 de boți s-au calificat în fiecare joc în care au participat. Clasamentul este descriptiv: rosterurile s-au rotit, deci nu fiecare bot a întâlnit toți ceilalți în același joc. Raportul detaliat conține media, mediana și deviația averii nete, cash-ul, inventarul, rangurile, victoriile și rezultatele pe fiecare joc.

## Fișiere

- Raport leaderboard: `svai/benchmark/local-20-game-all-bots-2026-12-05/report.md`
- Agregate pe bot: `svai/benchmark/local-20-game-all-bots-2026-12-05/summary.csv`
- Rezultate individuale: `svai/benchmark/local-20-game-all-bots-2026-12-05/games.csv`
- Înregistrări complete: `svai/benchmark/local-20-game-all-bots-2026-12-05/records/`
- Runner reproductibil: `svai/benchmark/local_all_bots_20_games.py`
