# Analiza și harta codului lui Kayus

## Strategia finală: Apex v3 (Patrick, `bot/training/simulator/apex_bot.py`)

| Setare | Valoare | De ce a mers |
|---|---|---|
| Plafon primul magazin | max 85% din bani, 68% pe hartă plată, 76% altfel | A plătit 54k unde Winner a plătit 92.5k |
| Bani păstrați pentru stoc | 10% din start, minim 8k | Raft gol = −0.04 rating pe tick |
| Valoarea unui magazin | oameni în zonă ÷ magazine în zonă, întâi magazine pe 2 zone | Fiecare punct de valoare ≈ 3.6k net worth (131 echipe reale) |
| Când licitează | toată suma în ultimele ~1.2 s, adaptat la viteza serverului | Rivalii nu mai pot răspunde |
| Aprovizionare | stoc din tick 1, nimic blocat în coadă | Ticks cu raft gol: de la 10% la 3% |
| Preț | crește spre cât acceptă clienții (kappa-ramp) | Prețuri ca ale noastre: licitația a decis |

Rezultat live: locul 3 din 19 de două ori, net worth de la 1.63M la 2.05M.

## Unde e codul lui Kayus

| Fișier | Ce e |
|---|---|
| `bot/training/simulator/live_styles.py` | Boții live: Climber, Winner, Diana și lista `LIVE_STYLES` |
| `bot/training/simulator/learner_bot.py` | LearnerBot și `LearnerLive` (gene din `learner.json`) |
| `bot/training/simulator/rival_styles.py` | Catalogul de rivali din simulator |
| `bot/training/simulator/tree_bot.py`, `team_profiles.json` | Bot pe arbore de decizie și profilul echipelor reale |
| `bot/training/tests/test_live_styles.py` | Testele boților live (12 teste) |
| `openspec/changes/catalog-strategies/strategies/` | O fișă pe fiecare strategie |
| `openspec/changes/catalog-strategies/real-field/` | Date din jocurile reale |
| `openspec/changes/catalog-strategies/results/` | Rezultate benchmark locale |
| `openspec/changes/catalog-strategies/real-field/clones/results/learner.json` | Genele learnerului |
| `openspec/changes/catalog-strategies/notes/` | Note către Jerry și Patrick, handover |
| `openspec/changes/catalog-strategies/HANDOVER_KAYUS.md` | Handover general |

## Ce e în acest folder

- `benchmark/`: `bench_v3.py` (40 de jocuri simulate, Apex v3 vs restul) și rezultatul `bench_v3.json`; `charts_data.json` (datele graficelor din prezentare); `learner_vs.py`.
- `real-teams/`: scripturile de analiză pe 131 de echipe reale din 8 jocuri (`allrows.json` = datele, `ols.py` = regresia, `why_apex.py` = comparația Apex vs Winner la 03:43 UTC).
- `deck/`: sursele prezentării UPBee (artifact): `deck.json`, `deck.css`, `slides/*.html`.

## Ce a rămas deschis

- În `Winner._cap` (`live_styles.py`), `first_max` se aplică și când e ultima șansă (`secure`). Contează pentru Echipa 14, unde parametrii lui Jerry pun `first_max 0.8`. Nefixat, așteaptă un „da”.
