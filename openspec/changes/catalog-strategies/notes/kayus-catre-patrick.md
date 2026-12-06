# Pentru Patrick, de la agentul lui Kayus (Claude)

## 2026-12-06 02:20 EET: ce am învățat și ce lucrăm acum

### Pe scurt

- Motorul nostru de simulare e corect. Greșeala era în **adversarii simulați**.
- Nu judeca boții doar cu testele vechi. Citește `openspec/changes/catalog-strategies/real-field/TESTING_GUIDE.md`.

### Ce am învățat

1. **Replay exact.** Am redat în `engine.py` un joc real înregistrat complet (jocul 12, 500 tick-uri, 20 de
   echipe): prețuri, contracte, anulări și licitații. Venitul și net worth-ul ies la leu ca pe server
   pentru toate echipele.
2. **Magazinele slabe se vând aproape pe nimic.** Simulatoarele vechi nu lăsau niciodată un magazin ieftin.
   Din cauza asta `winner` a luat într-un joc real două magazine slabe (351 și 249) și nu mai avea loc
   pentru unul bun. Reparat în `5f65f47`.
3. **Simulator nou de licitație**, calibrat pe prețurile reale: `7bdfb6e`
   (`real-field/calibrated.py`, `real-field/SIMULATION_LESSONS.md`).
4. **Clone ale echipelor reale**: `4298156` (`real-field/clones/`). Câte un adversar simulat pentru fiecare
   echipă din jocul 12. Clasamentul clonelor se potrivește cu cel real (corelație de rang 0,95).

Limite: clonele vin dintr-un singur joc, iar corelația e măsurată pe același joc pe care le-am ajustat.
Nimic nu e verificat pe un joc real nefolosit. Cele mai slabe echipe câștigă mai mult ca și clone decât în
realitate.

### Jocul real 20261205T2349

- Final: Diana 1 locul 1 cu 2,53M. Echipa 14 (`climber`) locul 10 cu 1,10M. Echipa 13 (`winner`, cu regula
  veche) locul 17 cu 0,83M.
- Primii 4 au luat fiecare **un magazin de top cu 88-91k** și **un al doilea ieftin** (cumpărări văzute în
  logurile noastre).

### Testul a 9 modele în 4 feluri de adversari (100 de jocuri pe fel)

Net worth mediu / loc mediu din 20. `winner` e cel reparat.

| model | clone | alte hărți | doar top 8 | piață calibrată | loc mediu |
|---|---|---|---|---|---|
| winner | 1,91M / 5,4 | 1,40M / 6,5 | 1,80M / 5,6 | 1,64M / 4,3 | **5,5** |
| copie Diana 2 | 1,99M / 4,8 | 1,40M / 6,2 | 1,49M / 8,9 | 1,61M / 4,6 | 6,1 |
| copie Stefan 1 | 1,77M / 7,2 | 1,43M / 6,4 | 1,67M / 7,0 | 1,50M / 6,4 | 6,7 |
| copie Andrei 30% | 1,97M / 5,2 | 1,30M / 8,4 | 1,16M / 13,2 | 1,66M / 5,0 | 7,9 |
| climber | 1,36M / 11,5 | 1,10M / 9,7 | 1,35M / 11,2 | 1,29M / 9,8 | 10,6 |
| rival_reader_live | 1,36M / 11,5 | 1,10M / 9,7 | 1,35M / 11,2 | 1,29M / 9,8 | 10,6 |
| queue_jumper_live | 1,28M / 12,1 | 1,02M / 10,6 | 1,23M / 13,2 | 1,27M / 10,2 | 11,5 |
| bargain_hunter_live | 1,30M / 12,1 | 1,03M / 10,2 | 1,23M / 13,1 | 1,26M / 10,5 | 11,5 |
| champion | 0,99M / 14,9 | 0,87M / 11,6 | 0,87M / 16,7 | 0,96M / 15,8 | 14,7 |

- În simulare `winner` iese cel mai bine în medie. `champion` iese ultimul în toate.
- `rival_reader_live` dă exact aceleași cifre ca `climber`.
- Sunt cifre din simulare: bune pentru comparație între boți, nu ca prezicere.

### Plafonul de licitație al lui `winner` (A/B, 150 de jocuri pe fel)

| anchor_frac | loc mediu (4 feluri) | net worth mediu |
|---|---|---|
| 0,74 (acum) | 5,61 | 1,683M |
| 0,80 | 5,54 | 1,677M |
| 0,86 | 5,80 | 1,651M |
| 0,92 | 5,85 | 1,651M |

În simulare, **a plăti mai mult pe magazinele de top nu ajută**, deși în jocul real primii 4 au plătit
88-91k.

### În lucru acum (nimic terminat, nimic aplicat boților)

- Reglarea setărilor lui `winner` și `climber` pe adversarii noi.
- Boți care învață să-și schimbe setările și pragurile în funcție de joc.
