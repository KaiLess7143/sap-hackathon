# bot/training — RL experiment (simulator + PPO)

Experiment paralel, izolat de botul de concurs (`bot/cmd/bot`). Vezi
[`PLAN.md`](PLAN.md) pentru design complet. Scurt: un simulator Python
rapid al regulilor SpiceRush + o politică PyTorch antrenată cu PPO în
self-play împotriva unui pool de adversari variați.

## Instalare

```sh
cd bot/training
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## Smoke test local (CPU, câteva minute, înainte de a porni pe server GPU)

Rulează din rădăcina `sap-hackathon/` (nu din `bot/training/`), ca modulele
relative să se rezolve corect:

```sh
python3 -m bot.training.sim_validate
python3 -m bot.training.train --config bot/training/configs/smoke.yaml
```

`sim_validate` rulează un scenariu determinist și printează traiectoria
tick-cu-tick (vezi "Validare față de serverul real" mai jos).

Pentru un smoke test rapid de antrenare, copiază `configs/default.yaml` →
`configs/smoke.yaml` și redu `ppo.num_envs` (ex. 4) și `train.total_updates`
(ex. 10) și `train.device: cpu` — confirmă doar că bucla rulează și
`mean_final_net_worth` nu e NaN/crash, nu că politica a învățat ceva.

## Antrenare pe server (GPU 4GB)

```sh
cd sap-hackathon
pip install -r bot/training/requirements.txt
python3 -m bot.training.train --config bot/training/configs/default.yaml
```

- Checkpoint-uri salvate periodic în `bot/training/checkpoints/` (gitignored
  — sunt artefacte binare, nu le comitem).
- Întrerupe oricând (Ctrl+C) și reia cu:
  `python3 -m bot.training.train --resume bot/training/checkpoints/latest.pt`
- Urmărește linia de log: `mean_final_net_worth` ar trebui să crească peste
  balanța de start (100,000) pe măsură ce antrenarea avansează.

## Evaluare

```sh
python3 -m bot.training.eval --checkpoint bot/training/checkpoints/latest.pt --episodes 50
```

Joacă politica salvată împotriva boților euristici variați (nu self-play,
nu random — adversarii cei mai relevanți) și raportează net worth mediu și
rangul mediu printre adversari.

## Validare față de serverul real

Simulatorul e o reimplementare, nu serverul real — vezi "Known
approximations" în `simulator/engine.py`. Înainte să ai încredere în orice
politică antrenată pe el:

1. Rulează `python3 -m bot.training.sim_validate` și notează traiectoria
   printată (ownership după licitație, net worth per tick).
2. Reproduce manual *același* scenariu pe serverul real: pornește-l local
   (`../../SpiceRush/README.md`), conectează 2 echipe, licitează 1 pe
   magazine până fiecare are 2, apoi la primul tick din PLAYING semnează
   manual un contract cu primul furnizor (cantitate 10, preț = prețul
   furnizorului, durată = maximul permis) și setează prețul la
   `pricePerUnit × 1.2`, din Player Console.
3. Compară valorile de net worth per tick din `GET /game/state`/leaderboard
   cu cele printate de `sim_validate` — ar trebui să fie identice sau foarte
   apropiate (mici diferențe de rotunjire sunt ok; o divergență mare arată
   un bug în `simulator/engine.py`).

Fă asta de câteva ori pe parcursul dezvoltării simulatorului, nu doar o
singură dată la final.

## Ce NU face asta (încă)

- Nu înlocuiește botul de concurs — e experiment separat (PLAN.md §8).
- Nu rulează politica live împotriva serverului real (ar fi nevoie de un
  mic adaptor HTTP care să citească greutățile salvate — pas ulterior,
  manual, după ce rezultatele din `eval.py` arată că merită).
