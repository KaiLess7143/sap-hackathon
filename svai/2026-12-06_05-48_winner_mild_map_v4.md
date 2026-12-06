# Winner nou pe hartă cu populație ușor redistribuită — 2026-12-06 05:48 EET

## Ce s-a schimbat pe `main`

Înainte de test am verificat actualizările Winner care nu erau în codul folosit la jocul ID 4. Codul rulat acum este versiunea de pe `main` (`79373cf`, incluzând `fe09dd6`, `9320f99` și `966ca5f`). Schimbări relevante:

- așteaptă magazinele din top 3 ale hărții și păstrează banii pentru ele;
- pentru magazinul de top atacat în ultima fereastră, poate oferi peste oferta maximă estimată a rivalilor, în limita plafonului de 92.500;
- a eliminat reducerea sub media zonei la prețuri;
- învață în joc un multiplicator de preț din evoluția ratingului și a cererii.

## Hartă și lineup

Am încărcat pe serverul Java local harta `Default Mild Population Mix 2026-12-06` (ID 2). Layout-ul, magazinele și furnizorii sunt aceiași ca pe Default; populația a fost redistribuită moderat și cu totalul neschimbat (2.680):

| Zonă | Default | Varianta testată |
|---|---:|---:|
| Sandsong Ridge | 450 | 420 |
| Flint Ridge | 350 | 380 |
| Sandgrouse Basin | 400 | 380 |
| Sunflare Refuge | 390 | 410 |
| Celelalte 4 zone | neschimbat | neschimbat |

Jocul Java ID 5 a avut 20 de echipe distincte, 500 tick-uri și 10 secunde pe rundă de licitație. Am păstrat Winner, Diana, Adaptive Snipe T500, Sniper și alți rivali deja măsurați și am introdus Counter, Rival Reader Live, Queue Jumper Live, Bargain Hunter Live, Playbot Naive, Margin Shield și Lean JIT.

- Licitațiile: aproximativ 05:39–05:43 EET.
- Faza PLAYING: 05:43:21–05:47:31 EET, 500/500 tick-uri.
- Loguri locale: `/tmp/winner-v4-live/`.

## Rezultat

**Winner Current V4 a câștigat jocul: locul 1/20, net worth 1.536.120, venituri 3.205.494 și două magazine.** A terminat cu sold 1.535.166 și ratinguri 4,89 / 4,53 la magazinele sale.

| Loc | Bot | Net worth | Venituri | Magazine |
|---:|---|---:|---:|---:|
| 1 | Winner Current V4 | 1.536.120 | 3.205.494 | 2 |
| 2 | Playbot Smart V4 | 1.404.808 | 2.990.347 | 1 |
| 3 | Adaptive Snipe V4 | 1.239.459 | 2.703.013 | 2 |
| 4 | Counter V4 | 1.180.752 | 2.276.892 | 1 |
| 5 | Rival Reader Live V4 | 1.000.870 | 2.076.553 | 1 |
| 6 | Value Aggressive V4 | 931.968 | 2.264.154 | 2 |
| 7 | Adaptive Incremental V4 | 907.790 | 2.134.116 | 2 |
| 8 | Sniper V4 | 739.007 | 1.347.033 | 1 |
| 9 | Sniper T500 V4 | 734.093 | 1.608.651 | 1 |
| 10 | Queue Jumper Live V4 | 686.296 | 1.335.331 | 1 |

## Ce a făcut Winner la licitație

Winner a așteptat primele licitații și a intrat când au apărut magazine pe care le-a evaluat în top:

- Runda 108: a ridicat oferta la 91.500 pentru Badlands Spice Vault; Counter a răspuns cu 92.500 și a câștigat acel magazin.
- Runda 109: Winner a oferit 91.500 pentru Creosote Dry Goods 2 și a câștigat. BigZone Fighter ajunsese la 90.000, iar Margin Shield la 85.000.
- Runda 114: după ce Diana a ridicat la 4.092, Winner a câștigat Gazelle Water Market 2 cu 4.250. Prima încercare de 3.214 fusese egală cu oferta curentă și a fost respinsă; Winner a corectat-o la următoarea evaluare.

Plata totală Winner a fost 95.750 pentru două magazine. Counter a câștigat cursa directă la 92.500, dar a terminat pe locul 4 cu un singur magazin. Winner a combinat o achiziție de top contestată cu un al doilea magazin ieftin și a câștigat clasamentul.

## Interpretare și următorul test

Acesta este un rezultat real al serverului local împotriva unui lineup mai greu și pe o hartă ușor schimbată. Nu este comparație pereche cu ID 4: s-au schimbat atât codul Winner, cât și harta și lineup-ul. Pentru a atribui câștigul noilor reguli, următorul pas bun este un set de jocuri cu seed-uri diferite și aceeași hartă/lineup între Winner nou și baseline-ul anterior.

- JSON complet: `runs/results/20261206-0539-jerry-winner-v4/local_java_game5.json`
- ZIP-ul hărții pentru reproducere: `runs/results/20261206-0539-jerry-winner-v4/mild_population_map.zip`
