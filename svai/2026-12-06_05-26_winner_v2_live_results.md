# Winner V2 — joc Java live și rezultate — 2026-12-06 05:26 EET

## Rulare

Am pornit versiunea Winner din `main` (`eb4730c`) într-un joc pe serverul Java local. Jocul ID 4 a avut 20 de strategii distincte, fiecare cu nume propriu, pe harta Default: 500 tick-uri, 500 ms/tick și licitații de 10 secunde.

Licitațiile au început aproximativ la 05:14 EET; faza PLAYING a început la 05:18:40 EET și s-a încheiat la 05:22:51 EET, după 500/500 tick-uri.

## Rezultat Winner

**Winner Current V2: locul 3 din 20, net worth 1.510.375, venituri 3.146.148, două magazine.**

În jocul ID 3, versiunea anterioară terminase pe locul 4, cu net worth 1.022.210, venituri 2.091.744 și un magazin. Diferența între aceste două rulari este +488.165 net worth pentru V2, dar harta/seed-ul nu au fost controlate identic; rezultatul sugerează îmbunătățire, nu o concluzie statistică.

Winner V2 a trimis oferte incrementale acceptate (HTTP 200), de exemplu 13.880 → 26.197 → 34.500 în runda 77. O ofertă din runda 79 a fost refuzată o dată cu HTTP 429 (`BID_RATE_LIMITED`) din cauza cooldown-ului; următoarele oferte au fost acceptate. Acesta e un punct de timing de verificat în jocuri repetate.

## Clasament final

| Loc | Bot | Net worth | Venituri | Magazine |
|---:|---|---:|---:|---:|
| 1 | Adaptive Snipe T500 V2 | 2.513.042 | 6.653.833 | 2 |
| 2 | Diana V2 | 1.608.506 | 3.881.857 | 2 |
| 3 | Winner Current V2 | 1.510.375 | 3.146.148 | 2 |
| 4 | Adaptive Incremental V2 | 1.168.934 | 2.836.037 | 2 |
| 5 | Bargain Hunter T500 V2 | 764.703 | 1.593.738 | 2 |
| 6 | BigZone Fighter V2 | 725.310 | 2.149.349 | 1 |
| 7 | Value Aggressive V2 | 692.214 | 1.717.821 | 2 |
| 8 | Apex V2 | 682.783 | 1.471.706 | 1 |
| 9 | Queue Jumper T500 V2 | 511.422 | 1.154.640 | 1 |
| 10 | Two Store V2 | 509.667 | 1.111.458 | 1 |
| 11 | Secure First V2 | 505.633 | 1.109.256 | 1 |
| 12 | Rival Reader V2 | 450.509 | 955.298 | 1 |
| 13 | Sniper V2 | 393.256 | 636.086 | 1 |
| 14 | Champion V2 | 386.772 | 794.591 | 1 |
| 15 | Playbot Smart V2 | 269.944 | 550.762 | 1 |
| 16 | Monopoly Hunter V2 | 180.630 | 306.545 | 1 |
| 17 | Sniper T500 V2 | 100.000 | 0 | 0 |
| 17 | Adaptive Snipe V2 | 100.000 | 0 | 0 |
| 19 | Zone Portfolio V2 | 38.728 | 418.228 | 1 |
| 20 | Cash Fortress V2 | 0 | 0 | 1 |

## Artefacte și limite

- Rezultatul complet al serverului Java: `runs/results/20261206-0514-jerry-winner-v2/local_java_game4.json`.
- Logul local al Winner este în `/tmp/winner-live-v2/winner.log`.
- Este un singur joc live; pentru alegerea versiunii câștigătoare trebuie repetate jocurile pe mai multe seed-uri și comparate pereche.

## De ce a terminat Adaptive Snipe T500 V2 înaintea lui Winner

Nu l-a depășit pe Winner în aceleași licitații. Adaptive Snipe T500 a trimis oferte sub oferta curentă și a primit HTTP 400 în ambele licitații pe care Winner le-a câștigat:

- Runda 77, Gazelle Supply Counter (store ID 15): Winner a ridicat oferta până la 34.500 și a câștigat. Diana urcase la 33.000, iar Adaptive Incremental la 24.697. Adaptive Snipe T500 a încercat 15.398 după ce oferta curentă ajunsese la 24.697; serverul a respins-o.
- Runda 81, Cinder Night Market (store ID 8): Value Aggressive a urcat la 12.000, apoi Winner a câștigat cu 13.500. Adaptive Snipe T500 a încercat 2.667 după ce oferta curentă ajunsese la 9.450; serverul a respins-o.

Adaptive Snipe T500 a luat apoi alte două magazine ieftine în runde târzii: Badlands Spice Vault (store ID 20) cu 50 și Malachite Salt Shop (store ID 24) cu 50. Totalul plătit pentru cele două a fost 100. A mai trimis 1.009 pentru Mirage Trading Post, dar Champion a urcat ulterior la 85.000 și a câștigat acea licitație.

Deci avantajul observat a venit din faptul că a ajuns la două magazine ieftine și a generat venituri de 6.653.833; Winner a plătit 48.000 pentru cele două magazine ale sale și a generat venituri de 3.146.148. Este dovada unui rezultat dintr-un singur joc, nu încă o regulă generală.
