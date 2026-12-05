# Benchmark bots SpiceRush — 5 decembrie 2026

## Rezumat executiv

Acest raport folosește un benchmark local de **50 de jocuri**, cu **20 de echipe** în fiecare joc: cei 19 candidați analizați și un StrongBot de control. Candidații au fost amestecați aleator între locurile de start pentru fiecare seed (`20263000`–`20263049`). Toți cei 19 candidați au avut 50/50 calificări în acest set.

| Rang mediu | Bot | Net worth mediu | Deviație standard | Rang mediu din 20 | Calificare | Magazine proprii medii |
|---:|---|---:|---:|---:|---:|---:|
| 1 | PPO40 | 130.792 | 35.523 | 1,78 | 50/50 | 1,78 |
| 2 | PPO_storefirst100 | 123.659 | 39.005 | 2,02 | 50/50 | 1,78 |
| 3 | Expert discret | 91.496 | 37.819 | 3,32 | 50/50 | 1,84 |
| 4 | MultiSupplier | 57.107 | 32.127 | 5,68 | 50/50 | 1,00 |
| 5 | Adaptive | 46.027 | 23.953 | 7,54 | 50/50 | 1,00 |
| 6 | Heuristic H4 | 35.217 | 1.088 | 5,50 | 50/50 | 1,00 |
| 7 | Heuristic H7 | 34.113 | 1.073 | 6,40 | 50/50 | 1,00 |
| 8 | Heuristic H3 | 31.485 | 1.055 | 7,86 | 50/50 | 1,00 |
| 9 | Heuristic H6 | 30.549 | 896 | 8,68 | 50/50 | 1,00 |
| 10 | Heuristic H2 | 29.383 | 927 | 9,84 | 50/50 | 1,00 |
| 11 | Heuristic H5 | 28.161 | 887 | 10,94 | 50/50 | 1,00 |
| 12 | Heuristic H1 | 26.985 | 956 | 11,88 | 50/50 | 1,00 |
| 13 | SupplierHoarder | 25.162 | 6.823 | 12,10 | 50/50 | 1,18 |
| 14 | StyleSwitcher | 19.237 | 2.675 | 16,98 | 50/50 | 1,28 |
| 15 | PriceCutter | 18.499 | 4.625 | 16,82 | 50/50 | 1,34 |
| 16 | Strong direct | 17.874 | 5.292 | 17,14 | 50/50 | 1,32 |
| 17 | HighBidder | 17.814 | 5.133 | 15,56 | 50/50 | 1,00 |
| 18 | Strong | 17.239 | 6.177 | 17,58 | 50/50 | 1,26 |
| 19 | Sloppy | 11.250 | 6.467 | 19,14 | 50/50 | 1,00 |

Controlul StrongBot auxiliar a avut net worth mediu 18.950, rang mediu 17,26 și 50/50 calificări. Net worth-ul este averea brută din joc. Calificarea și rangul sunt prezentate separat; nu amestec averea brută cu penalizarea de eligibilitate de 300.000 folosită de alte rapoarte.

## Grafice

Bare de net worth mediu și dispersie:

![Net worth mediu și deviația standard](report/mean_net_worth.png)

Calificarea și rangul mediu:

![Calificări și rang](report/qualification_and_rank.png)

Scor și rang în fiecare seed:

![Net worth per seed](report/net_worth_by_seed.png)

![Rang per seed](report/rank_by_seed.png)

Media cumulată pe măsură ce intră jocurile în eșantion:

![Net worth cumulativ](report/cumulative_net_worth.png)

## Strategia și evaluarea fiecărui bot

| Bot | Strategie licitație și joc | Ce măsoară evaluarea |
|---|---|---|
| PPO40 | Politică PPO checkpoint update 40; alege magazinul, participarea și oferta din observație, apoi preț/contracte. | Net worth, rang, calificare și numărul de magazine în 50 seeduri; locul este rotit. |
| PPO_storefirst100 | PPO continuat până la update 100, cu normalizarea avantajelor separat pe faze și adversari orientați să cumpere primul magazin. | Aceleași 50 seeduri și aceleași meciuri ca PPO40; evaluarea pereche arată efectul checkpointului. |
| Expert discret | Acțiuni euristice discrete pentru licitație și administrarea magazinelor. | Aceleași metrici în același lobby mixt. |
| Strong direct | Alege magazine cu populație acoperită mare și licitează incremental; operează cu preț și contracte fixe. | Baseline determinist pentru a compara valoarea învățării PPO. |
| Strong | StrongBot cu preț 45, cantitate țintă 225 și plafon normal de licitație 30.000; caută magazine cu populație mare și poate lua al doilea magazin. | Avere, rang și magazine dobândite față de celelalte stiluri. |
| Adaptive | Prioritizează magazinele multi-zonă cât sunt disponibile, apoi folosește fallback cu o zonă; ridică agresiv oferta pentru primul magazin în lobby aglomerat. În joc: preț 44 și cantitate 100. | Calificare garantată în eșantion, rang și scor față de variantele fixe. |
| HighBidder | Moștenește selecția Strong și ridică plafonul de cumpărare până la 60.000, păstrând 20.000 pentru operare. | Costul licitației ridicate comparat cu averea finală și rangul. |
| PriceCutter | Licitează ca Strong; operează cu preț mic, 28, ca să atragă cererea și ratingul. | Efectul prețului mai mic asupra net worth-ului, cu aceeași rotație a locurilor. |
| SupplierHoarder | Licitează ca Strong; oferă furnizorilor un premium de 4 și încearcă livrări apropiate de capacitate. | Compromisul dintre volum/capacitate, costul inputurilor și rang. |
| MultiSupplier | Licitație adaptivă; distribuie livrările în cantități mai mici la cei mai ieftini trei furnizori. | Efectul diversificării furnizorilor asupra averii și stabilității între seeduri. |
| StyleSwitcher | Licitează ca Strong; începe cu prețul 28 și îl crește la 45 după jumătatea jocului. | Dacă schimbarea de preț în timp bate politica de preț fix. |
| Sloppy | Licitează agresiv ca HighBidder, dar întârzie prețurile și contractele în primele trei tickuri. | Costul întârzierii în joc, scorul și poziția față de rivali. |
| Heuristic H1 | HeuristicBot: ofertă de bază 20% din sold, marjă 1,10× cost furnizor; contracte de 10 unități, max. 3. | Varianta H1 din setul configurat, aceeași evaluare pe seeduri și locuri. |
| Heuristic H2 | 30% din sold, marjă 1,20×. | Compară efectul ofertei și marjei cu H1–H7. |
| Heuristic H3 | 40% din sold, marjă 1,30×. | Idem, cu aceeași cantitate și durată de contract. |
| Heuristic H4 | 50% din sold, marjă 1,40×. | Cea mai agresivă ofertă și cea mai ridicată marjă dintre primele patru. |
| Heuristic H5 | 25% din sold, marjă 1,15×. | Configurație moderată între H1 și H2. |
| Heuristic H6 | 35% din sold, marjă 1,25×. | Configurație intermediară ofertă/marjă. |
| Heuristic H7 | 45% din sold, marjă 1,35×. | Configurație agresivă, dar sub H4. |

Toate H1–H7 semnează contracte de până la 10 unități, durată maximă 20 tickuri și maximum trei contracte, în limita capacității furnizorului. Pentru primul magazin, HeuristicBot ridică oferta când magazinele rămase se apropie de numărul echipelor fără magazin.

## Harta și poziția magazinelor

Toate cele 50 de jocuri au folosit harta `default` (același fingerprint). În repository este disponibilă o singură hartă, deci benchmarkul nu poate estima încă generalizarea între hărți.

- 8 zone, populație totală 2.680; minim 220, maxim 450, media 335 locuitori/zonă.
- 24 magazine: 19 deservesc o zonă, 5 deservesc două zone.
- 7 furnizori; capacitate cumulată 5.027 unități/tick; prețuri 18–24, medie aproximativ 21,86.
- În lobby sunt 20 de echipe și 24 magazine; sunt suficiente pentru calificare dacă licitațiile nu consumă magazinele rămase pentru a doua locație înainte să cumpere ceilalți prima.

| Magazin | Zone deservite (populație) | Populație acoperită | Capacitate raft |
|---|---|---:|---:|
| Goldsand Trading Post | Drywell Refuge (290) | 290 | 310 |
| Dustveil Trade Depot | Flint Ridge (350) | 350 | 350 |
| Addax Dry Goods | Hoopoe Ridge (290), Aloe Refuge (220) | 510 | 310 |
| Sandgrouse Caravan Market | Drywell Refuge (290) | 290 | 310 |
| Aloe Water Market | Aloe Refuge (220), Drywell Refuge (290) | 510 | 310 |
| Sunstone Trading Post | Sandgrouse Basin (400) | 400 | 400 |
| Juniper Water Market | Hoopoe Ridge (290) | 290 | 310 |
| Cinder Night Market | Flint Ridge (350) | 350 | 350 |
| White Cliff Caravan Market | Sandgrouse Basin (400) | 400 | 400 |
| Ginger Salt Shop | Sandsong Ridge (450) | 450 | 440 |
| Basalt Outfitter | Sunflare Refuge (390) | 390 | 390 |
| Duneshade Trade Depot | Aloe Refuge (220) | 220 | 220 |
| Ashfall Waystation | Suncrest Reach (290) | 290 | 310 |
| Gazelle Water Market | Hoopoe Ridge (290) | 290 | 310 |
| Gazelle Supply Counter | Sandsong Ridge (450) | 450 | 440 |
| Heat Haze Provision House | Flint Ridge (350) | 350 | 350 |
| Mesquite Market Hall | Sunflare Refuge (390) | 390 | 390 |
| Sandfire Exchange | Sandsong Ridge (450) | 450 | 440 |
| Creosote Dry Goods | Aloe Refuge (220), Suncrest Reach (290) | 510 | 310 |
| Badlands Spice Vault | Sandgrouse Basin (400), Sunflare Refuge (390) | 790 | 400 |
| Mirage Trading Post | Sandgrouse Basin (400) | 400 | 400 |
| Mesa Salt Shop | Sunflare Refuge (390) | 390 | 390 |
| Gazelle Trading Post | Suncrest Reach (290) | 290 | 310 |
| Malachite Salt Shop | Sandsong Ridge (450), Flint Ridge (350) | 800 | 440 |

Fișierul [map_stores.json](benchmark/map_stores.json) păstrează și identificatorii de zonă. Nu avem coordonate geometrice x/y în harta furnizată; „poziția” din raport înseamnă relația magazin–zone și populația deservită, fără să inventez coordonate.

## Cum se interpretează rezultatul

PPO40 conduce acest benchmark, cu rang mediu 1,78 și net worth mediu 130.792. PPO_storefirst100 este al doilea, cu rang mediu 2,02 și scor mediu 123.659. Expertul discret este al treilea. Aceasta este o comparație într-un lobby în care toți candidații joacă simultan, nu 19 turnee izolate; fiecare stil schimbă licitația și oportunitățile celorlalți.

Toți candidații au calificat în 50/50 jocuri în acest eșantion. Asta nu demonstrează calificare garantată în orice seed sau pe altă hartă. Deviația standard descrie variația între jocuri; pentru o concluzie de diferență PPO ar fi nevoie de analiză pereche per seed și interval de încredere, în plus față de tabelul agregat.

## Artefacte și reproducere

- [Raport HTML cu toate graficele](benchmark/report/benchmark_report.html)
- [Rezultate pe fiecare bot și seed](benchmark/games.csv)
- [Statistici agregate](benchmark/report/summary.csv)
- [Locația fiecărui magazin în zone](benchmark/map_stores.json)
- [Aggregate brut exportat](benchmark/aggregate.csv)

Benchmarkul este simulator local, nu meci HTTP/SSE pe server. Modelele PPO sunt checkpointurile `gpu_twenty_player/update_000040.pt` și `gpu_twenty_storefirst/update_000100.pt`. Cele 50 de jocuri sunt comparație descriptivă; pentru inferență statistică formală se recomandă bootstrap pereche al diferențelor pe seed.
