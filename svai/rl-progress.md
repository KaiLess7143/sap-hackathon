# SpiceRush RL — jurnal de lucru

Actualizat: 2026-12-05, ora locală Europe/Bucharest. Ramura curentă: `sv_commits`.

## Obiectiv

Construim o strategie cu scor și clasament cât mai bune în jocul real.
Antrenez și evaluez politici RL pe GPU, le compar cu strategii deterministe
puternice și păstrez în botul de concurs numai o variantă validată.

## Pași de lucru

1. Verific ramura lui Andrei și regulile serverului oficial.
2. Rulez teste de fidelitate pentru simulator și teste pentru PPO.
3. Antrenez mai multe variante, păstrând checkpointurile separat.
4. Compar variantele pe aceleași seeduri, inclusiv cu un rival puternic.
5. Validez un candidat într-un meci pe serverul oficial înainte de portarea în botul Go.
6. Notez rezultatele aici și fac commit/push la aproximativ 10 minute de lucru.

## Ce am făcut

- Am integrat `fix/real-game-simulator` în ramura RL și am păstrat harta
  oficială inclusă în proiect. Commitul meu: `4901285`.
- Am confirmat CUDA pe NVIDIA GTX 1050 Ti și am vectorizat eșantionarea și
  calculul probabilităților PPO. Capetele fără efect sunt mascate.
- Am adăugat expertul discret cu două magazine, preantrenarea din demonstrații,
  un adversar direct puternic și comparația pe seeduri pereche. Commitul meu:
  `9318214`.
- Commitul utilizatorului `68b66ca` pe `sv_commits` conține evaluarea cu
  adversar puternic, configurația de finetuning cu critic redus și marcarea
  auditului OpenSpec ca terminat. Nu am refăcut acest commit.
- Cele 24 de teste Python trec. Verificarea contra serviciilor Java oficiale
  de la commitul `1144c9b17402ff915b6285eb0aecfedd45bafaf0` a trecut:
  24 de scenarii economice, 480 de tickuri și 4 scenarii de licitație.

## Rezultate pe 20 de seeduri separate

Setări: harta implicită, 50 tickuri, trei adversari. `qualified` înseamnă
fără descalificare. Scorurile sunt `mean net worth` din simulator.

| Candidat | 3 euristici slabe | 1 rival puternic + 2 euristici | Calificare |
| --- | ---: | ---: | ---: |
| RL preantrenat, 200 demonstrații, 20 epoci | 367.498 | 222.097 | 20/20 în ambele |
| PPO standard, checkpoint update 20 | 374.375 | neevaluat | 20/20 contra celor slabi |
| PPO standard, checkpoint update 199 | 123.308 | neevaluat | 3/20 contra celor slabi |
| PPO cu critic redus, checkpoint update 20 | neevaluat | 235.325 | 20/20 |
| PPO cu critic redus, checkpoint update 99 | neevaluat | 238.977 | 20/20 |
| RL preantrenat v2, 500 demonstrații, 50 epoci | **387.380** | **268.340** | **20/20 în ambele** |
| Expert discret | 435.256 | 275.216 | 20/20 în ambele |
| Strategie directă cu două magazine | 445.572 | 297.682 | 20/20 în ambele |

V2 este cel mai bun model neural măsurat până acum, dar rămâne sub strategia
directă. Checkpointul este `bot/training/checkpoints/expert_pretrain_v2.pt`
(ignorat de Git); fișierele modelului trebuie păstrate separat dacă se mută
pe alt calculator. Configurațiile și codul sunt în Git.

Confirmare pe alte 30 de seeduri (`20261220`–`20261249`) cu un rival puternic:
RL v2 **278.122**, rang **1,53/4**, 30/30 calificări; expertul discret
288.693, rang 1,73/4; strategia directă 314.064, rang 1,57/4. Astfel,
diferența de scor persistă pe un set nou, deși modelul și expertul câștigă
mai multe poziții decât strategia directă în unele jocuri.

## Comenzi de reproducere

```sh
/home/jerry/sao/.venv/bin/python -m unittest discover -s bot/training/tests -q
/home/jerry/sao/.venv/bin/python -m bot.training.pretrain --config bot/training/configs/gpu_probe.yaml --episodes 500 --epochs 50 --seed 20261207 --output bot/training/checkpoints/expert_pretrain_v2.pt
CUDA_VISIBLE_DEVICES= /home/jerry/sao/.venv/bin/python -m bot.training.compare --checkpoint bot/training/checkpoints/expert_pretrain_v2.pt --episodes 20 --seed 20261206 --strong-rivals 1
CUDA_VISIBLE_DEVICES= /home/jerry/sao/.venv/bin/python -m bot.training.compare --checkpoint bot/training/checkpoints/expert_pretrain_v2.pt --episodes 30 --seed 20261220 --strong-rivals 1
```

## Următorii pași

1. Extind evaluarea pe seeduri noi și pe configurații mai competitive; aleg
   checkpointul după scorul de evaluare, nu după ultimul update PPO.
2. Verific dacă o rundă de PPO pornită din v2 poate depăși v2 fără colaps.
3. Pornesc serverul oficial local și compar un meci complet. Verificarea Java
   de acum este la nivelul serviciilor; nu acoperă HTTP, SSE sau concurență.
4. Decid integrarea în botul live doar după rezultatul de pe server.

## Context și memorie

Eu păstrez contextul acestei conversații cât timp este disponibil. Jurnalul
acesta păstrează deciziile între sesiuni. Ce a învățat rețeaua se află în
checkpointurile `.pt`, nu în memoria conversației.
