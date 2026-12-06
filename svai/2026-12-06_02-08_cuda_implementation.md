# Implementare simulator CUDA local — 2026-12-06 02:08 EET

## Obiectiv

Validăm un simulator SpiceRush batch pe CUDA local (GTX 1050 Ti, 4 GB), cu jocuri de 20 de echipe și 500 tick-uri, păstrând simulatorul CPU drept referință. Licitația rămâne CPU; acțiunile și tranzițiile economice PLAYING sunt portate progresiv pe GPU. Nu am rulat antrenare.

## Cod adăugat

- `bot/training/simulator/cuda_benchmark.py` — tranziții GPU batch cu Engine CPU sincronizat la fiecare tick; folosit pentru testele exacte de tranziție și măsurarea transferurilor.
- `bot/training/simulator/cuda_tensor_engine.py` — stare economică rezidentă pe GPU, tick-uri fără copierea întregului Engine, sloturi contracte crescute la nevoie și inserare cu ID-uri stabile.
- `bot/training/simulator/cuda_strongbot_actions.py` — setare de preț și decizii StrongBot batch-native, cu ordinea echipelor, cheltuieli și ID-uri contracte păstrate.
- `bot/training/simulator/cuda_tensor_full_game.py` — benchmark full-game pereche: licitații CPU, aceeași hartă/seed/ordine, acțiuni rezidente CUDA și comparație economică periodică.
- `bot/training/simulator/cuda_full_game.py` — benchmark anterior pentru comparația per-tick prin adaptorul Engine.
- `bot/training/simulator/map_variants.py` și `bot/training/tests/test_map_variants.py` — variații reproductibile de hartă de maximum ±5%, fără schimbarea topologiei.
- `bot/training/simulator/bench_batch.py` și `bot/training/benchmark_batch.py` — benchmarkuri reproductibile CPU pentru loturi mari și profile variate.

## Rezultate de verificare

### Paritate CUDA

- 8 jocuri × 20 echipe × 500 tick-uri în motorul economic rezident: balanțe, venituri, stocuri, proprietari, capacități, contracte, net worth, calificare și memorie publică identice la fiecare tick; drift maxim al ratingului `6,64e-8`.
- 4 jocuri complete × 20 echipe × 500 tick-uri, seeduri `20261206–20261209`: paritate economică și leaderboard final trecute; rating delta maxim `7,06e-8`; memorie publică necomparată în runnerul StrongBot.
- Teste pentru variații de hartă: 4/4 trecute.
- `py_compile` pentru modulele noi: trecut.

### Viteză

Benchmark full-game final, după fixurile pentru sloturile de contracte și ordinea prefixurilor:

| Backend | Timp total | Jocuri/s | Componente dominante |
|---|---:|---:|---|
| CPU Engine | 0,858 s | 4,66 | licitații 0,227 s; acțiuni 0,200 s; tranziții 0,430 s |
| CUDA rezident | 3,176 s | 1,26 | acțiuni CUDA 1,293 s; tranziții GPU 1,642 s |

CUDA a rulat de aproximativ **3,7× mai lent** pentru jocuri complete în acest test. Folosirea stării rezidente a redus transferurile, dar dispatch-ul PyTorch pentru acțiuni și tranziții mici încă domină.

Un benchmark izolat, fără acțiuni între tick-uri, a măsurat la batch 128 × 500 tick-uri 5,652 s CUDA față de 6,580 s CPU serial (aprox. 16% mai rapid). Acesta nu reprezintă un rollout de antrenare.

Ca reper separat, runnerul CPU multi-proces a rulat 100 de jocuri cu 20 de profile × 500 tick-uri în 5,179 s pe 4 procese (19,31 jocuri/s). Nu comparăm direct acest număr cu testul CUDA full-game, deoarece rosterul și modul de paralelizare diferă.

## Limitări și pași următori

- Backendul CUDA full-game este corect pentru profilurile StrongBot testate, dar încă nu accelerează simularea completă; nu îl folosim la antrenare în forma actuală.
- Licitațiile rămân CPU, iar runnerul StrongBot nu compară memoria publică.
- Următorul pas de performanță este reducerea dispatch-urilor și mutarea acțiunilor/observațiilor într-un rollout cu batch nativ, apoi repetarea benchmarkului împotriva CPU multi-proces pe același roster și aceleași seeduri.
- Commiturile se fac acum la finalul acestui pas, conform cererii; antrenarea nu a fost pornită.
