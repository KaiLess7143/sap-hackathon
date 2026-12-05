## Why

Change-ul `catalog-strategies` (Kayus) produce boții cu reguli pe care pipeline-ul MoE îi folosește ca profesori
pentru experți. Tot din acești boți se alege și varianta de rezervă: conform regulii de selecție din
`openspec/PIPELINE.md`, în concurs joacă botul cu reguli cel mai bun, dacă niciun agent învățat nu-l bate.
Așa că fiecare punct de net worth câștigat de un bot cu reguli ridică „podeaua” echipei.

Acum boții au parametri fixi, aleși de mână: plafon de licitație, preț, markup, buffer de cantitate etc.
Cercetarea din `research/strategy/` arată că acești parametri valorează zeci de mii la net worth.
Prețul 33 în loc de 44 costă 31–60k, premium 0 în loc de +1 costă 35–41k, iar lipsa ciclului de
rambursare costă 13–21k. Valoarea optimă depinde și de context: câte echipe sunt fără magazin, câți
rivali sunt în zonă, câți bani mai avem și tick-ul curent.

## What Changes

- **15 boți cu reguli**, derivați din `research/strategy/STRATEGII.md` (S1–S13). Fiecare bot are un
  schelet de reguli fix și un spațiu de parametri declarat (`PARAM_SPACE`: nume, interval, default).
  Boții intră în `rival_styles.py` prin change-ul `catalog-strategies`. Lista e în `design.md` D1.
- **MLP de parametri cu memorie** (`bot/training/param_mlp.py`): o rețea mică recurentă, câte una
  per bot (29 de intrări publice + 8 de memorie → 32 → K parametri). Primește starea jocului,
  comportamentul observat al rivalilor (în jocul curent și în jocurile anterioare din serie) și
  scoate valorile parametrilor la fiecare decizie. Rețeaua e inițializată astfel încât să dea exact default-urile, deci înainte de antrenare
  botul se poartă identic cu varianta cu reguli.
- **Tuning prin simulări** (`bot/training/tune_es.py`): evolution strategies pe ponderile MLP-ului,
  cu fitness = percentila net worth-ului în lobby, penalizat pentru jocurile fără magazin (DNQ).
  Tuning-ul are două faze: CMA-ES pe parametri constanți, apoi ES pe MLP-ul întreg.
- **Liga celor 15**: fiecare bot se antrenează contra celorlalți 14 (versiunile curente), plus
  stilurile existente și snapshot-urile PPO v5, în lobby-uri de 8–24 echipe. Jocurile sunt grupate
  în serii de 3, ca în concurs.
- **Hărți random** (`bot/training/simulator/map_gen.py`): zone, magazine, furnizori, cash, durata și
  latența se trag aleator la fiecare joc, ca botul să învețe jocul, nu harta.
- **Notebook Colab** (`bot/training/notebooks/tune_strategy_bots.ipynb`) care rulează tuning-ul pe CPU,
  cu checkpoint pe Google Drive.
- **Ponderi tunate** în `bot/training/tuned/<bot>.json`, de câțiva KB fiecare. Le citesc atât
  `live.py`, cât și pasul de imitație.

## Capabilities

### New Capabilities
- `tuned-rule-bots`: boți cu reguli al căror vector de parametri e produs de un MLP mic, antrenat cu ES
  în simulator; include protocolul de fitness, liga și exportul ponderilor.

### Modified Capabilities
<!-- none: openspec/specs/ e gol -->

## Impact

- New: `bot/training/param_mlp.py`, `bot/training/tune_es.py`, `bot/training/simulator/map_gen.py`,
  `bot/training/rival_memory_features.py`, `bot/training/notebooks/tune_strategy_bots.ipynb`,
  `bot/training/tuned/*.json`, `bot/training/tests/test_param_mlp.py`.
- `bot/training/simulator/rival_styles.py`: cei 15 boți (făcuți în `catalog-strategies`, același owner)
  primesc `PARAM_SPACE` și un hook `self.p(name)`.
- Consumat de: `train-strategy-experts` (profesori mai buni), `evaluate-candidates` (Jerry) și
  `deploy-live-moe` (botul cu reguli de rezervă).
- Nu atinge `interface.py`, `env.py`, `ppo.py` și nici change-urile lui Patrick.
