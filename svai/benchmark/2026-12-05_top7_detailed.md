# Benchmark detaliat pentru primii 7 agenți

Analiză suplimentară a **acelorași 50 de jocuri deja rulate**, fără simulări noi și fără antrenare. Cei șapte candidați au jucat simultan pe harta default, alături de ceilalți candidați și de botul auxiliar. Locurile au fost amestecate per seed. Comparațiile sunt pereche: fiecare diferență folosește rezultatele ambilor agenți din același joc și seed.

## Rezultatele pe jocuri

| Bot | Net worth mediu | SD între jocuri | Rang mediu /20 | Calificări | Magazine proprii medii | Jocuri cu avere peste PPO40 |
|---|---:|---:|---:|---:|---:|---:|
| PPO40 | 130.792 | 35.884 | 1,78 | 50/50 | 1,78 | — |
| PPO_storefirst100 | 123.659 | 39.401 | 2,02 | 50/50 | 1,78 | 21/50 |
| Expert discret | 91.496 | 38.203 | 3,32 | 50/50 | 1,84 | 13/50 |
| MultiSupplier | 57.107 | 32.454 | 5,68 | 50/50 | 1,00 | 4/50 |
| Adaptive | 46.027 | 24.196 | 7,54 | 50/50 | 1,00 | 1/50 |
| Heuristic H4 | 35.217 | 1.099 | 5,50 | 50/50 | 1,00 | 0/50 |
| Heuristic H7 | 34.113 | 1.084 | 6,40 | 50/50 | 1,00 | 0/50 |

SD este deviația standard a averii în jocuri individuale; nu reprezintă eroarea mediei. Toate calificările au fost 50/50 în eșantionul acesta.

## Diferențe pereche față de PPO40

Intervalele sunt aproximări normale de 95% pentru media diferențelor pe seed (`medie ± 1,96 × SE`), nu intervale bootstrap.

| Bot comparat cu PPO40 | Diferență medie (bot − PPO40) | Interval 95% | Victorii la avere /50 |
|---|---:|---:|---:|
| PPO_storefirst100 | −7.134 | [−22.956, 8.689] | 21 |
| Expert discret | −39.296 | [−55.200, −23.393] | 13 |
| MultiSupplier | −73.685 | [−87.410, −59.961] | 4 |
| Adaptive | −84.765 | [−97.360, −72.170] | 1 |
| Heuristic H4 | −95.575 | [−105.498, −85.653] | 0 |
| Heuristic H7 | −96.679 | [−106.561, −86.797] | 0 |

PPO40 și PPO_storefirst100 au interval pereche care include zero; aceste 50 jocuri nu stabilesc o diferență clară între checkpointuri. Pentru ceilalți cinci, intervalele calculate sunt sub zero față de PPO40. Acest lucru descrie performanța pe harta și rosterul testate; nu dovedește superioritate pe alte hărți sau în meciuri de server.

## Grafice pentru top 7

![Net worth mediu și variație](report/mean_net_worth.png)

![Calificare și rang mediu](report/qualification_and_rank.png)

![Avere pe seed](report/net_worth_by_seed.png)

![Rang pe seed](report/rank_by_seed.png)

![Media cumulată](report/cumulative_net_worth.png)

## Ce spun rezultatele pentru fiecare

- **PPO40:** cel mai bun rezultat agregat aici; rang mediu 1,78 și cea mai mare avere medie. Are medie cu aproximativ 7,1k peste PPO_storefirst100, dar diferența pereche rămâne neconcludentă în 50 seeduri.
- **PPO_storefirst100:** aproape de PPO40; averea medie e cu 5,5% mai mică, rangul mediu cu 0,24 locuri mai slab. A câștigat 21/50 comparații directe la avere față de PPO40.
- **Expert discret:** locul 3 și calificare perfectă în eșantion; diferența pereche față de PPO40 este −39,3k, cu intervalul calculat sub zero.
- **MultiSupplier:** produce în medie un singur magazin și are rang mediu 5,68; în acest lobby de 20 de strategii a câștigat 4/50 jocuri la avere față de PPO40.
- **Adaptive:** un magazin în medie, calificare 50/50; rang mediu 7,54. Rezultatul este inferior PPO40 în 49/50 seeduri.
- **Heuristic H4:** cele mai bune rezultate dintre heuristici fixe după avere (35,2k) și rang mediu 5,50. Variația mică vine din comportamentul aproape determinist și regulile comune ale lobbyului.
- **Heuristic H7:** avere medie 34,1k, rang mediu 6,40; puțin sub H4 pe aceste seeduri.

## Ce înseamnă „rang” aici

Rangul din CSV este calculat în lobby-ul complet de 20 de echipe, cu calificarea ordonată înaintea averii. Tabelul nu este un mini-turneu cu numai șapte agenți: rezultatele fiecăruia reflectă concurența și licitațiile schimbate de ceilalți 12 candidați și controlul auxiliar. În toate jocurile analizate, toți cei șapte s-au calificat.

## Fișiere

- [Raport HTML top 7](top7/report/benchmark_report.html)
- [Rezultate pe joc pentru top 7](top7/top7_games.csv)
- [Statistici pereche și intervale](top7/top7_summary.csv)
- [Tabel victorii cap-la-cap](top7/top7_pairwise.csv)
- [Toate rândurile originale ale benchmarkului](games.csv)
