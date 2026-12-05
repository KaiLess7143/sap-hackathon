# Main review for Patrick

**Data și ora:** 2026-12-05 21:31 (Europe/Bucharest)  
**Main inspectat:** `ecf7a5d`  
**Scop:** status R5 și rezultate utile pentru evaluarea boților cu mai mulți adversari de același stil.

## Statusul pe main

- `20261205-2140-patrick-r5-ppotests` a trecut: 6/6 teste PPO la commitul `484ce61`.
- Cererea R5 de cod/teste `20261205-2130-patrick-r5-code-tests` eșuase anterior cu 2 eșecuri PPO la commitul `261473e`; testul separat de după aceea a trecut, deci problema nu mai apare în ultima rulare PPO disponibilă.
- `20261205-2029-kayus-tune-round1` este marcată `running` din nou pe T4. Jurnalul spune că prima încercare a fost repusă în coadă după aproximativ 10 minute.
- Sunt 13 cereri R5 de datagen pentru cei 13 experți păstrați. Ele sunt normale și încă nu au rezultate; vor aștepta terminarea cererii active. `collect: []` este compatibil cu `r5.py`, care urcă shard-urile în Hugging Face sub `r5/data/<expert>`.
- Lista `train-strategy-experts/tasks.md` și nota ei de status sunt în urmă: fișierele `bc.py`, `bot.py`, `ppo_kl.py` și `r5.py` există deja pe main, dar taskurile aferente sunt încă nebifate și nota spune că `experts/` conține doar `datagen.py` și `policy.py`. Patrick ar trebui să reconcilieze checkboxes după ce confirmă implementările și rulările.

## Rezultat nou pentru testarea aglomerării

Pe branchul `codex/bigzone-crowding-study` am rulat 100 de seed-uri comune pentru fiecare lobby de 20 de echipe, cu 1/5/10/15 copii BigZoneFighter. Fără modificări la simulator sau la parametri:

| Copii BigZone | Avere netă medie / copie | Rang mediu | Calificări |
|---:|---:|---:|---:|
| 1 | 419.916 | 9,10 | 100% |
| 5 | 369.161 | 10,17 | 100% |
| 10 | 321.694 | 11,49 | 97,8% |
| 15 | 283.015 | 12,68 | 78,7% |

La 5, 10 și 15 copii, intervalele pereche aproximative de 95% pentru scăderea averii față de o singură copie exclud zero. `queue_jumper` a rămas puternic la densitățile 1–10, iar `rival_reader` a ieșit bine la densitatea 15. Raportul complet este în branchul de mai sus, la `svai/benchmark/bigzone-crowding-100-seed-2026-12-05/report.md`.

## Sugestie pentru următoarea evaluare R5

Păstrați rosteruri diverse, dar includeți și mai multe instanțe ale strategiilor care licitează pe aceleași magazine mari. Raportați separat averea netă și rata de calificare: la densitate mare, agenții pot avea bani rămași, dar să piardă runda pentru că nu au magazin. Rezultatul acesta e un stress test cu reguli fixe, nu dovadă că un expert antrenat va reproduce comportamentul profesorului.

Nu am schimbat codul lui Patrick și nu am pornit cereri Colab noi în acest review.
