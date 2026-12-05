# Benchmark local pentru loturi SpiceRush — 2026-12-06 01:40 EET

## Scop

Măsurăm întâi cât de repede rulează simulatorul CPU pentru 20 de echipe și 500 de tick-uri, apoi comparăm cu backendul CUDA numai după validarea parității. Acest document separă throughput-ul de performanța strategiilor.

## Mediu

- Branch: `sv_commits`
- GPU disponibil în PyTorch: NVIDIA GTX 1050 Ti, 4 GB
- Harta: harta oficială implicită din branchul curent
- Durată joc: 500 tick-uri
- Batch de strategii: 20 de profile StrongBot, 20 echipe/joc
- Seeduri: `20261206`–`20261305`

## CPU baseline: 100 jocuri, 4 procese

Comandă:

```bash
/home/jerry/sao/.venv/bin/python -m bot.training.simulator.bench_batch \
  --episodes 100 --workers 4 --playing-ticks 500 --seed 20261206 \
  --json /tmp/spicerush_cpu_strong_100.json \
  --csv /tmp/spicerush_cpu_strong_100.csv
```

Rezultat: **5,179 s**, **19,31 jocuri/s** (69.508 jocuri/oră); 20 echipe/joc, toate cele 20 de profile au obținut magazin în toate cele 100 de seeduri. Fișierele JSON/CSV sunt temporare în `/tmp` și nu sunt incluse în Git.

| Profil | Net worth mediu | Mediană | Rang mediu | Victorii |
|---|---:|---:|---:|---:|
| agent_07 | 471.665 | 532.460 | 3,85 | 35 |
| agent_05 | 469.612 | 519.125 | 4,57 | 6 |
| agent_15 | 466.723 | 527.337 | 4,09 | 30 |
| agent_13 | 459.310 | 519.125 | 4,94 | 11 |

Clasamentul este exploratoriu; 100 seeduri pe simulare nu validează transferul la serverul real.

## CPU throughput, simulatorul complet cu un candidat fix

Comandă: `python -m bot.training.benchmark_batch --episodes 100 --playing-ticks 500 --seed 20261206 --csv /tmp/spicerush_cpu_100_500.csv --progress-every 20`

Rezultat: **18,75 s**, **5,33 jocuri/s**; StrongBot candidat a calificat 100/100, net worth mediu 42.130, mediană 39.981, rang mediu 16,57/20. Acesta e un benchmark de runtime cu alt roster de adversari; nu se compară strategic cu tabelul de mai sus.

## Cod și verificări

- `bot/training/simulator/map_variants.py`: generează variații reproductibile de maximum ±5% la populații/capacități și păstrează topologia; testele focalizate au trecut 4/4.
- `bot/training/simulator/bench_batch.py`: benchmark reproducibil pentru 20 de profile, 20 echipe și 500 tick-uri, cu workers și export JSON/CSV.
- `bot/training/benchmark_batch.py`: runner de benchmark pentru candidați și seeduri pereche.
- Verificare sintaxă `py_compile` și `git diff --check`: trecute.
- `bot/training/simulator/cuda_benchmark.py`: backend batch opțional și verificare differential tick-cu-tick în lucru. **Nu avem încă rezultat CUDA.**

## Interpretare și următorii pași

CPU multiprocessing deja rulează 100 jocuri/500 tick-uri în aproximativ 5 secunde pe această mașină. CUDA trebuie să depășească acest reper end-to-end, nu doar să mute operații pe GPU. Backendul actual lasă licitația și ordonarea contractelor pe CPU; vom separa timpul jocurilor complete de timpul tranzițiilor PLAYING sintetice și vom respinge backendul dacă starea deviază față de CPU.

Nu s-a rulat antrenare. După testele paritate CUDA: măsurăm loturi 8/16/32, raportăm VRAM și runtime, apoi alegem dacă full training merită pornit pe GPU.
