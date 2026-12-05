# 01 — Economia licitației și evaluarea magazinelor (SpiceRush)

Domeniu: licitație (SEQUENTIAL / ZONE_PARALLEL), valoarea fiecărui magazin, capital de lucru,
politică de licitare, exploit-uri pe rezoluția la închidere, strategii de "denial".
Toate cifrele vin din scripturile din `research/strategy/scripts/auction/` (citate la fiecare rezultat),
rulate pe simulatorul validat (`sim-ref/bot/training/simulator`, read-only) + model analitic.

Rulare (din `research/strategy/scripts/auction/`):

```sh
source "/Users/vic/Documents/hackathon sap/sap-hackathon/bot/training/.venv/bin/activate"
export PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref"
python store_values.py      # Q1, Q2: tabel valori magazine, shelf check, calitatea rivalului
python working_capital.py   # Q3: capital de lucru, NW în funcție de bid
python short_games.py       # regimuri T<20 / T<30 (durata max a contractelor)
python seq_auction_mc.py    # Q4, Q7: Monte-Carlo licitație secvențială (~30 s)
python snipe_timing.py      # Q5: marjă de latență pentru sniping
python parallel_fallback.py # Q6: FALLBACK (demo + MC ZONE_PARALLEL)
python denial.py            # Q7: break-even denial
```

---

## 0. Rezumat (TL;DR)

1. **Un magazin valorează mult mai mult decât cash-ul de start.** La T=50 un magazin în monopol aduce
   114k (Duneshade, 220 pop) … 400k (Malachite, 800 pop); împărțit cu 1 rival: 56k–204k
   (`store_values.py`). Constrângerea reală e **cash-ul** (bid-urile nu pot depăși balanța), nu valoarea.
   Prețul plătit pe magazin e pierdere pură în net worth (manual "The Goal").
2. **Capacitatea raftului NU e constrângerea** pe harta default la preț optim: cererea optimă de monopol
   e ≈0.49 × populație/tick < shelf pentru toate cele 24 de magazine (`store_values.py` §1b).
   Valoarea ∝ **Σ_zone P_z / n_z** (n_z = magazine deținute în zonă). Shelf-ul afișat în SSE e aproape irelevant.
3. **Monopol mic vs zonă mare partajată:** 220 monopol (114k) ≈ 450/2 (116k); 290 monopol (149k) > 450/2;
   450/3 (78k) < orice monopol. Monopolul e și **robust** (imun la termenul de preț din rating, care cere ≥2 vânzători).
   Magazinele multi-zonă (Malachite, Badlands, apoi Addax/Aloe Water/Creosote) domină.
4. **Capitalul de lucru saturează la ~20k (1 magazin) / ~30k (2 magazine)** la T=50; chiar cu 500 rămași
   faci 70% din profit (`working_capital.py`). Deci bid maxim "fără pierdere operațională" ≈ 80k pentru
   un singur magazin, ≈70k total pentru 2.
5. **Așteptarea e mult mai ieftină** (N≤11 ⇒ ofertă > cerere): la N=8 runde 1–4 se vând cu ~45k în medie,
   9–12 au mediana 2, după runda ~16 nu mai licitează nimeni (`seq_auction_mc.py`). Politica recomandată
   (răbdătoare + preferință pentru magazine valoroase + fereastră anti-DNQ) dă la N=8 mix E[NW] 319k vs 219k
   pentru "cumpără imediat" și P(locul 1) 36% vs 8%. **Dar** așteptarea pură fără fereastră anti-DNQ dă
   DNQ 38–100% la N=16.
6. **Sniping la ultima secundă e dominant** (lider nu își poate ridica bid-ul, deadline fix, 500 ms cooldown,
   SSE la 250 ms): marjă optimă ~20–40 ms pe localhost/LAN, ~80–100 ms la RTT 60 ms, ~150 ms pe wifi
   (`snipe_timing.py`). La ≥300 ms înainte de deadline un rival reactiv aproape sigur răspunde.
7. **`GET /leaderboard` arată balanța tuturor rivalilor în orice fază** ⇒ prețul maxim posibil al oricărui
   rival e public; "bid = max(cash rivali eligibili)+1" câștigă **cu certitudine** în SEQUENTIAL.
8. **FALLBACK este imposibil în SEQUENTIAL** (singura mutație de balanță în AUCTION e plata la close) și
   **real în ZONE_PARALLEL** (demo reprodus în simulator). Exploatarea lui ("floor bids") e situațională și
   poate strica valoarea (2 magazine în aceeași zonă/batch).
9. **T<20 (durată max contract = 1) ⇒ niciun magazin nu poate livra niciodată** ⇒ magazinele valorează 0;
   cumperi exact 1 magazin la preț minim doar ca să eviți DNQ.

---

## 1. Modelul economic (bază pentru tot restul)

Mecanică (manual "How Customers Shop", "How Ratings Work"; `SimulationEngine.java:383-406, 547-559`):

- clienții unei zone se împart între **magazinele deținute** proporțional cu rating-ul
  (`SimulationEngine.java:384` filtrează `owner != null`; magazinele nevândute nu primesc nimic);
- `willing = round(round(customers×1.5) × (1 − p/R))`, `R = k × media prețurilor listate = 3 × 21.857 = 65.571`;
- termenul de preț din rating e 0 dacă în zonă vinde un singur magazin (`SimulationEngine.java:552`);
- contract de D tick-uri plătit integral, livrează de la `startTick+1` ⇒ cel mult **D−1 livrări**
  (`ContractService.java:123` `endTick = currentTick + D`; manual "Timing and refund example").
  Cost efectiv pe unitate livrată: `c_eff = c × D/(D−1)`.
- durata max: `max(1, min(T, floor(0.1·T)))` (`ContractService.java:83-85`).

Profit/tick al unui magazin cu clienți C la preț optim: `p* = (R + c_eff)/2`,
`π = 1.5·C·(R − c_eff)²/(4R)`. Pe cap de locuitor (`store_values.py` §1):

| T | D max (folosit) | c_eff (c=18) | p* | profit/cap/tick (c=18) | profit/cap/tick (c=22) |
|---|---|---|---|---|---|
| 16 | 1 | ∞ | – | **0** | 0 |
| 50 | 5 | 22.50 | 44.0 | 10.61 | 8.29 |
| 100 | 10 | 20.00 | 42.8 | 11.88 | 9.67 |
| 200 | 20 (10) | 20.00 | 42.8 | 11.88 | 9.67 |
| 500 | 50 (10) | 20.00 | 42.8 | 11.88 | 9.67 |

Pool total pe hartă (toate zonele acoperite, T=50, c=18): 10.61 × 2,680 × 49 tick-uri de vânzare
≈ **1.39M** de împărțit între echipe. Modelul analitic e confirmat de motor: Ginger monopol T=50
simulat 231,680 vs analitic 233,940; Duneshade 113,753 vs 114,370 (diferențe < 1%; multi-zonă −4%
din cauza capacității furnizorului de 18).

Regimuri de lungime (`short_games.py`, Ginger monopol, motor):

| T | D max | profit sim |
|---|---|---|
| 16, 19 | 1 | **0** (contract D=1 expiră în coadă; verificat: status EXPIRED, stoc 0) |
| 20–29 | 2 | 42.8k–63k (1 livrare la 2 tick-uri plătite, c_eff=36) |
| 30 | 3 | 111k |
| 50 | 5 | 232k |
| 100 | 10 | 529k |

---

## 2. Q1 — Monopol în zonă mică vs zonă mare împărțită

**Răspuns: valoarea e ∝ populația efectivă `Σ_z P_z / n_z`; raftul nu contează; monopolul câștigă când
`P_mic > P_mare / n`, iar la egalitate monopolul e preferabil fiindcă e robust la războaie de preț.**

Shelf check (`store_values.py` §1b, T=50, p*=44): cererea optimă de monopol vs shelf —
Ginger 222/440, Duneshade 108/220, Addax 251/310, Malachite 394/440, Badlands 389/400.
**Niciun magazin nu e limitat de raft la prețul optim.** Raftul ar lega doar la prețuri sub ~22
(single-zone) sau sub ~39–43 (multi-zone) — adică doar boții care vând aproape de cost
(ex. playbot-ul de referință la 27).

Comparație directă (T=50, motor, toți operatorii identici, `store_values.py` §2):

| situație | pop efectivă | valoare T=50 |
|---|---|---|
| Monopol Aloe (Duneshade, 220) | 220 | 113,753 |
| Monopol zonă 290 (ex. Juniper) | 290 | 149,190 |
| Sandsong (450) împărțit cu 1 | 225 | 115,840 |
| Sandsong împărțit cu 2 | 150 | 77,575 |
| Malachite (450+350) împărțit cu 1 în fiecare zonă | 400 | 200,693 |
| Malachite monopol | 800 | 400,372 |

Calitatea rivalului în zona partajată (Ginger, 1 rival, `store_values.py` §4):

| rival | T=50 profitul nostru | T=200 profitul nostru |
|---|---|---|
| același operator optim | 115,840 | 530,408 |
| playbot de referință (preț 27, 3×10 unități) | 124,860 | 703,665 |
| undercutter (preț 30, stoc complet) | 106,540 | **360,133** (rating 0.90 vs 4.68) |
| magazin "mort" (cumpărat, niciodată aprovizionat) | 139,561 | 839,684 |
| (referință: monopol) | 231,680 | 1,056,467 |

Concluzii:
- Chiar un rival care nu face nimic îți fură ~40% din clienți la T=50 (rating-ul lui scade doar
  ~0.04/tick din stockout). Partajarea ≈ înjumătățire indiferent de calitatea rivalului pe jocuri scurte.
- Pe jocuri lungi, un rival care subcotează prețul te strivește prin termenul de preț din rating
  (−32% la T=200). **Monopolul e imun** (termenul e 0 cu un singur vânzător, `SimulationEngine.java:552`)
  și nu depinde de rating deloc (clienți = P×r/r = P).
- Statutul de monopol e incert până la sfârșitul licitației (ordinea e aleatorie). Folosește
  E[share] (tabelul din §3): zonele cu 3 magazine (Hoopoe, Drywell, Suncrest) au E[share] 0.49 la N=8,
  cele cu 4 magazine 0.37.

Etichetă: **SAFE**. Încredere: **high** (formulă + motor validat).

---

## 3. Q2 — Tabelul valorii magazinelor

Profit operațional pe tot jocul (fără prețul de licitație). "Sim" = motor validat, T=50, toți proprietarii
rulează același operator aproape-optim (ratinguri egale). A(T) = analitic monopol (c=18, D=min(maxD,10)).
E[share] = cota așteptată din populația magazinului dacă celelalte magazine deținute (2N−1) sunt aleatoare
(hipergeometric). Sursa: `store_values.py` §2.

| # | magazin | zone (pop) | shelf | Monopol T50 | +1 rival/zonă | +2 rivali/zonă | cash min (monopol) | A(16) | A(100) | A(200) | A(500) | E[share] N=2 | N=4 | N=8 | N=16 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Malachite Salt Shop | Sandsong (450) + Flint (350) | 440 | 400,372 | 200,693 | 137,680 | 64,450 | 0 | 940,648 | 1,890,797 | 4,741,245 | 0.82 | 0.62 | 0.37 | 0.25 |
| 2 | Badlands Spice Vault | Sandgrouse (400) + Sunflare (390) | 400 | 395,288 | 203,502 | 135,668 | 66,520 | 0 | 928,890 | 1,867,162 | 4,681,980 | 0.82 | 0.62 | 0.37 | 0.25 |
| 3 | Addax Dry Goods | Hoopoe (290) + Aloe (220) | 310 | 262,988 | 131,764 | 88,015 | 77,320 | 0 | 599,663 | 1,205,383 | 3,022,544 | 0.85 | 0.68 | 0.44 | 0.30 |
| 4 | Aloe Water Market | Aloe (220) + Drywell (290) | 310 | 262,988 | 131,764 | 88,015 | 77,320 | 0 | 599,663 | 1,205,383 | 3,022,544 | 0.85 | 0.68 | 0.44 | 0.30 |
| 5 | Creosote Dry Goods | Aloe (220) + Suncrest (290) | 310 | 262,988 | 131,764 | 88,015 | 77,320 | 0 | 599,663 | 1,205,383 | 3,022,544 | 0.85 | 0.68 | 0.44 | 0.30 |
| 6 | Ginger Salt Shop | Sandsong (450) | 440 | 231,680 | 115,840 | 77,575 | 80,020 | 0 | 529,114 | 1,063,573 | 2,666,951 | 0.82 | 0.62 | 0.37 | 0.25 |
| 7 | Gazelle Supply Counter | Sandsong (450) | 440 | 231,680 | 115,840 | 77,575 | 80,020 | 0 | 529,114 | 1,063,573 | 2,666,951 | 0.82 | 0.62 | 0.37 | 0.25 |
| 8 | Sandfire Exchange | Sandsong (450) | 440 | 231,680 | 115,840 | 77,575 | 80,020 | 0 | 529,114 | 1,063,573 | 2,666,951 | 0.82 | 0.62 | 0.37 | 0.25 |
| 9 | Sunstone Trading Post | Sandgrouse (400) | 400 | 205,883 | 103,317 | 68,878 | 81,370 | 0 | 470,324 | 945,399 | 2,370,623 | 0.82 | 0.62 | 0.37 | 0.25 |
| 10 | White Cliff Caravan Market | Sandgrouse (400) | 400 | 205,883 | 103,317 | 68,878 | 81,370 | 0 | 470,324 | 945,399 | 2,370,623 | 0.82 | 0.62 | 0.37 | 0.25 |
| 11 | Mirage Trading Post | Sandgrouse (400) | 400 | 205,883 | 103,317 | 68,878 | 81,370 | 0 | 470,324 | 945,399 | 2,370,623 | 0.82 | 0.62 | 0.37 | 0.25 |
| 12 | Basalt Outfitter | Sunflare (390) | 390 | 201,039 | 100,455 | 66,791 | 83,440 | 0 | 458,566 | 921,764 | 2,311,357 | 0.82 | 0.62 | 0.37 | 0.25 |
| 13 | Mesquite Market Hall | Sunflare (390) | 390 | 201,039 | 100,455 | 66,791 | 83,440 | 0 | 458,566 | 921,764 | 2,311,357 | 0.82 | 0.62 | 0.37 | 0.25 |
| 14 | Mesa Salt Shop | Sunflare (390) | 390 | 201,039 | 100,455 | 66,791 | 83,440 | 0 | 458,566 | 921,764 | 2,311,357 | 0.82 | 0.62 | 0.37 | 0.25 |
| 15 | Dustveil Trade Depot | Flint (350) | 350 | 180,543 | 90,794 | 60,671 | 84,430 | 0 | 411,533 | 827,224 | 2,074,295 | 0.82 | 0.62 | 0.37 | 0.25 |
| 16 | Cinder Night Market | Flint (350) | 350 | 180,543 | 90,794 | 60,671 | 84,430 | 0 | 411,533 | 827,224 | 2,074,295 | 0.82 | 0.62 | 0.37 | 0.25 |
| 17 | Heat Haze Provision House | Flint (350) | 350 | 180,543 | 90,794 | 60,671 | 84,430 | 0 | 411,533 | 827,224 | 2,074,295 | 0.82 | 0.62 | 0.37 | 0.25 |
| 18 | Goldsand Trading Post | Drywell (290) | 310 | 149,190 | 75,140 | 49,714 | 86,500 | 0 | 340,985 | 685,414 | 1,718,701 | 0.87 | 0.72 | 0.49 | 0.33 |
| 19 | Sandgrouse Caravan Market | Drywell (290) | 310 | 149,190 | 75,140 | 49,714 | 86,500 | 0 | 340,985 | 685,414 | 1,718,701 | 0.87 | 0.72 | 0.49 | 0.33 |
| 20 | Juniper Water Market | Hoopoe (290) | 310 | 149,190 | 75,140 | 49,714 | 86,500 | 0 | 340,985 | 685,414 | 1,718,701 | 0.87 | 0.72 | 0.49 | 0.33 |
| 21 | Ashfall Waystation | Suncrest (290) | 310 | 149,190 | 75,140 | 49,714 | 86,500 | 0 | 340,985 | 685,414 | 1,718,701 | 0.87 | 0.72 | 0.49 | 0.33 |
| 22 | Gazelle Water Market | Hoopoe (290) | 310 | 149,190 | 75,140 | 49,714 | 86,500 | 0 | 340,985 | 685,414 | 1,718,701 | 0.87 | 0.72 | 0.49 | 0.33 |
| 23 | Gazelle Trading Post | Suncrest (290) | 310 | 149,190 | 75,140 | 49,714 | 86,500 | 0 | 340,985 | 685,414 | 1,718,701 | 0.87 | 0.72 | 0.49 | 0.33 |
| 24 | Duneshade Trade Depot | Aloe (220) | 220 | 113,753 | 56,483 | 38,241 | 90,190 | 0 | 258,678 | 519,969 | 1,303,843 | 0.82 | 0.62 | 0.37 | 0.25 |

Citire: valoare așteptată ≈ Monopol(T) × E[share]. Exemplu N=8, T=50: Malachite ≈ 400k×0.37 ≈ 148k;
un magazin de zonă cu 3 magazine (290) ≈ 149k×0.49 ≈ 73k; Duneshade ≈ 42k. Pentru c=22 (furnizori
ieftini ocupați) înmulțește cu 0.78 (T=50). Ierarhia de țintă (pop. efectivă așteptată la N=8):
Malachite ≈ Badlands (~297) ≫ Addax / Aloe Water / Creosote (~223) ≫ Sandsong singles (168) >
Sandgrouse/Sunflare singles (~147) ≈ zone cu 3 magazine (141) > Flint singles (130) ≫ Duneshade (81).

**Verificarea estimării brute din enunț** ("~250 u/tick × 12–15 marjă × 45 tick-uri > 100k"):
ordinul de mărime e corect, dar mecanismul diferă: volumul e dat de populație×preț (0.49×P/n), nu de raft,
iar marja optimă e ~21.5 (p=44, c_eff=22.5), nu 12–15. Rezultat: 114k–400k pe magazin în monopol.

**Bid maxim rațional** = `min(cash − rezervă, V_magazin − V_alternativă)`. Cum V ≫ 100k aproape mereu,
plafonul e dat de cash, nu de valoare (vezi §4). Excepție: T<20 ⇒ V=0 ⇒ bid minim (doar anti-DNQ).

Etichetă: **SAFE**. Încredere: **high** pentru monopol/±rivali identici; **med** pentru E[share]
(presupune proprietari aleatori uniform).

---

## 4. Q3 — Capitalul de lucru și bid-ul maxim

Operator "top-up" cu cash limitat (`working_capital.py`): în fiecare tick completează pipeline-ul de livrări
pentru t+2 până la cererea prognozată, cât permite cash-ul.

Profit operațional T=50, D=5, în funcție de cash-ul rămas după licitație K:

| magazin(e) | K=500 | 1k | 2k | 5k | 10k | 20k | ≥30k | K pt 99% |
|---|---|---|---|---|---|---|---|---|
| Ginger monopol | 162,515 | 179,626 | 195,661 | 215,108 | 226,547 | 231,680 | 231,680 | 20k |
| Duneshade monopol | 87,872 | 96,078 | 103,432 | 111,333 | 113,753 | 113,753 | 113,753 | 10k |
| Malachite monopol | 265,221 | 296,127 | 325,664 | 362,379 | 386,894 | 405,255 | 406,511 | 20k |
| Ginger + Badlands | 377,854 | 425,627 | 471,438 | 528,821 | 569,512 | 605,051 | 620,276 | 30k |

- Randamentul capitalului e enorm (~2× la fiecare ciclu de 4–5 tick-uri), deci sub-capitalizarea costă
  doar câteva tick-uri de ramp-up: cu 500 rămași tot faci 70% din profit; funcția e universală
  `f(K/K_full)`: 0.025→0.70, 0.1→0.85, 0.25→0.93, 0.5→0.98, 1→1.0, unde `K_full ≈ W·c·D`.
- D=5 (maximul) rămâne cea mai bună durată chiar și la K=1k (179.6k vs 156k la D=3, 89k la D=2).
  La T=100, D=10 cere ~30k pentru 99%; sub ~2k e mai bun D=5.
- Necesar pentru throughput complet: **~20k pentru 1 magazin, ~30k pentru 2** (T=50);
  ~30k / 60k la T=100 cu D=10.

Net worth final dacă plătești B (T=50, D=5):

| magazin(e) | B=0 | 40k | 70k | 80k | 90k | 95k | 98k | 99.5k |
|---|---|---|---|---|---|---|---|---|
| Ginger monopol | 331,680 | 291,680 | 261,680 | 251,680 | 236,547 | 220,108 | 197,661 | 163,015 |
| Duneshade monopol | 213,753 | 173,753 | 143,753 | 133,753 | 123,753 | 116,333 | 105,432 | 88,372 |
| Malachite monopol | 506,312 | 466,312 | 436,511 | 425,255 | 396,894 | 367,379 | 327,664 | 265,721 |
| Ginger + Badlands | 720,276 | 680,276 | 647,754 | 625,051 | 579,512 | 533,821 | 473,438 | 378,354 |

Reguli derivate:
- **Store #1:** până la ~80k nu pierzi nimic operațional (pierzi doar B, 1:1). Peste 80k pierzi ~1.5–3
  unități de profit pentru fiecare unitate de bid. Chiar și la 99.5k un magazin bate DNQ (DNQ e clasat
  sub toți, indiferent de scor — manual "FINISHED").
- **Store #2:** suma ambelor bid-uri ≤ ~70k păstrează throughput complet pe 2 magazine.
- Dar "pot plăti" ≠ "trebuie să plătesc": prețul e determinat de cash-ul rivalilor, iar rundele târzii sunt
  aproape gratuite (§5).

Etichetă: **SAFE**. Încredere: **high** (motor), cu nota că operatorul e simplu (un operator mai bun
are nevoie de și mai puțin capital).

Observație secundară pentru agentul de aprovizionare: un contract reînnoit la **același** furnizor cere
capacitate 2q timp de un tick (activarea, pasul 3, vine înaintea expirării, pasul 4 — manual "What the
server does each tick"); cu q=395 pe Sandfire (593) a apărut în simulare o gaură de livrare.
Alternează furnizorii la reînnoire.

---

## 5. Q4 — Dinamica secvențială, risc DNQ, politică de licitare

### 5.1 Ordinea e aleatorie, dar structural rundele târzii sunt ieftine

- Rundele SEQUENTIAL sunt create iterând un `HashSet<Store>` (`GameService.java:493, 507-515`,
  `resolveMapStores` → `Collectors.toSet()` la `GameService.java:890-895`); `Store` nu are
  `equals/hashCode` ⇒ hash de identitate ⇒ ordine practic aleatorie la fiecare start. Nu se poate prezice.
- Cu N echipe × 2 sloturi vs 24 magazine: pentru **N ≤ 12 oferta ≥ cererea**, deci ultimele `24 − 2N`
  runde (cel puțin) nu mai au cumpărători. Pentru N ≥ 13 e penurie ⇒ risc DNQ real.
- Prețul de închidere pe poziția rundei (N=8, rivali "mixed", `seq_auction_mc.py`):

| runde | preț mediu (vândute) | median | P(nevândut) |
|---|---|---|---|
| 1–4 | 44,693 | 41,572 | 0.00 |
| 5–8 | 19,598 | 23,177 | 0.00 |
| 9–12 | 6,293 | 2 | 0.08 |
| 13–16 | 441 | 1 | 0.61 |
| 17–24 | – | – | 1.00 |

Playbot-ul de referință amplifică asta: licitează o singură dată (max(f·balanță, high+1)) în prima rundă
văzută și **nu mai licitează niciodată** (`pendingBids` nu se decrementează, `playbot/internal/strategy/naive.go`).
Cu m boți naivi, m−1 rămân fără magazin (DNQ) după runda 1.

### 5.2 Modelul MC

`seq_auction_mc.py`: 24 runde în ordine aleatorie; arhetipuri rivale — NAIVE (playbot), GREEDY (reactiv,
plafon f·cash, f∈[0.3,0.9]), VALUE (reactiv, plafon k·V_est), SNIPER (bid sigilat la final), PATIENT
(clone ale politicii noastre). Valoarea finală: model de cote egale + `f(K/K_full)` din §4; DNQ clasat ultimul.
Politica noastră ("patient"): snipe la `high+1` dacă ≤ plafon;

```
plafon = min(cash − rezervă, γ·100k·(V_s/V̄)^β)       # răbdare, preferință pentru magazine bune
dacă cererea rivalilor "bogați" + nevoia noastră ≥ rundele rămase:
    plafon = max(plafon, σ·(cash − rezervă))            # penurie
dacă avem 0 magazine și rundele rămase ≤ m: plafon = cash − 1000   # fereastră anti-DNQ
rezervă = 20k (pt store #1), 10k (pt store #2)
```

Rezultate selectate (T=50; 600 rulări/celulă; completul în output-ul scriptului):

| N | rivali | politica noastră | E[NW] | E[rank] | P(DNQ) | P(locul 1) |
|---|---|---|---|---|---|---|
| 4 | mixed | greedy f=0.8 (cumpără imediat) | 332,680 | 2.34 | 0 | 0.24 |
| 4 | mixed | **recomandat** g=0.20 m=6 σ=0.3 β=2 | 404,217 | 1.81 | 0 | 0.44 |
| 8 | greedy | greedy f=0.8 | 180,547 | 5.18 | 0 | 0.06 |
| 8 | greedy | **recomandat** | 297,779 | 1.72 | 0 | 0.54 |
| 8 | mixed | greedy f=0.8 | 218,753 | 4.42 | 0 | 0.08 |
| 8 | mixed | **recomandat** | 319,280 | 2.33 | 0 | 0.36 |
| 8 | smart | greedy f=0.8 | 206,576 | 5.77 | 0 | 0.05 |
| 8 | smart | **recomandat** | 278,073 | 3.52 | 0 | 0.22 |
| 16 | greedy | greedy f=0.8 | 94,559 | 11.56 | 0 | 0.00 |
| 16 | greedy | **recomandat** | 198,024 | 1.77 | 0 | 0.72 |
| 16 | smart | greedy f=0.8 | 142,357 | 6.40 | 0.157 | 0.10 |
| 16 | smart | **recomandat** | 150,905 | 7.70 | 0.023 | 0.16 |

Riscul DNQ al așteptării pure (γ=0.05, fără fereastră anti-DNQ, fără răspuns la penurie; 800 rulări):

| N | rivali | așteptare pură P(DNQ) | recomandat P(DNQ) |
|---|---|---|---|
| 4, 8 | toate | 0.000 | 0.000 |
| 16 | greedy | **1.000** | 0.000 |
| 16 | mixed | 0.379 | 0.003 |
| 16 | smart | 0.974 | 0.028 |

Efectul lungimii jocului (N=8, mixed):

| T | greedy f=0.8: E[NW] / P(1) | recomandat: E[NW] / P(1) |
|---|---|---|
| 16 | 41,518 / 0.23 | 98,545 / 0.54 (cheltuie ~1.5k) |
| 50 | 216,931 / 0.06 | 316,612 / 0.34 |
| 100 | 450,306 / 0.12 | 608,537 / 0.31 |
| 200 | 889,088 / 0.12 | 1,130,970 / 0.31 |
| 500 | 2,347,722 / 0.18 | 2,705,400 / 0.29 |

Pe jocuri lungi avantajul relativ al răbdării scade (prețul de licitație devine mic față de profit),
dar rămâne pozitiv; la T<20 singura variabilă e cât cheltui ⇒ răbdarea domină total.

### 5.3 Politica recomandată (concret)

1. **LOBBY:** citește `zones[].storeIds`, calculează pentru fiecare magazin populația efectivă așteptată.
   Ține-ți cash-ul; nimic nu se întâmplă înainte de licitație.
2. **În fiecare rundă:** citește `GET /leaderboard` (balanțele) + `GET /game/state` (proprietari) ⇒
   pentru fiecare rival: sloturi libere și cash. Calculează
   `rich_demand = Σ sloturi libere ale rivalilor cu cash > plafonul nostru răbdător`.
3. **Normal (ofertă > cerere):** plafon ≈ 20k × (V_s/V̄)² ⇒ ~58k pe Malachite/Badlands, ~20k pe un
   magazin mediu, ~5k pe Duneshade. Snipe la final cu `high+1` (§6).
4. **Penurie** (`rich_demand + nevoie ≥ runde rămase`): ridică plafonul la ~30% din cash disponibil;
   nu all-in (all-in la începutul penuriei a dat rank 11.6 la N=16 greedy).
5. **Anti-DNQ:** 0 magazine și ≤ 6 runde rămase ⇒ plafon = tot cash-ul − 1k. Orice magazin > DNQ.
6. **Endgame / certitudine:** dacă `max(cash rivali eligibili) + 1 ≤ plafon` ⇒ licitează exact atât,
   oricând în rundă (§6.3). În ultimele runde fără rivali eligibili cu sloturi, `1` câștigă.
7. **T<20:** cumpără exact 1 magazin la prețul minim posibil (orice cheltuială e pierdere netă), și abia
   în ultimele runde dacă N ≤ 11.

Etichetă: **SAFE**. Încredere: **med** — direcția (răbdare + anti-DNQ) e robustă în toate mixurile;
valorile exacte γ/σ/m depind de comportamentul real al rivalilor (necunoscut).

---

## 6. Q5 — Tactici de licitare sub mecanica reală

### 6.1 Sniping la ultima secundă — dominant

Mecanism: un bid e acceptat doar dacă `clock.instant() < endTime` (verificat de două ori,
`AuctionService.java:173, 197, 209-213`); deadline-ul nu se prelungește; liderul **nu își poate ridica**
bid-ul (`ALREADY_LEADING`, `AuctionService.java:187-189`); cooldown 500 ms consumat și de bid-urile
respinse (`AuctionBidLimiter.java:34-54`); starea licitației e difuzată la poll-ul de 250 ms și doar când
s-a schimbat (`SimulationEngine.java:224-231`).

Consecință: un rival reactiv care conduce cu plafon mare **nu poate răspunde** la un snipe venit în ultimele
~zeci de ms ⇒ plătești ~al doilea plafon, nu primul. Față de alți snipers devine licitație sigilată
first-price (cel mai mare bid final câștigă, plătește cât a oferit).

`snipe_timing.py` — P(câștig vs rival reactiv) în funcție de δ (ms înainte de deadline):

| rețea | δ optim | P(win) la optim | la δ=300 ms | la δ=500 ms |
|---|---|---|---|---|
| localhost | 20 ms | 0.998 | 0.002 | 0 |
| LAN / același DC | 40 ms | 0.992 | 0.02 | 0 |
| cloud (RTT ~60 ms) | 80–100 ms | 0.991 | 0.31 | 0.004 |
| wifi (RTT ~120 ms) | 150 ms | 0.957 | 0.67 | 0.07 |

Regulă: `δ ≈ max(40 ms, 1.5 × RTT_p95 + 3σ_offset_ceas)`. Calibrare în LOBBY: ~50× `GET /teams/me` pentru
RTT; offset-ul de ceas din evenimentul de deschidere a rundei (`start = endsAtEpochMs − roundDuration·1000`
exact, `AuctionService.java:93-97`, difuzat în același poll) ⇒ `offset ≈ t_recv_local − start − RTT/2`.
Riscuri: rețeaua competiției necunoscută; pierderea rundei dacă δ prea mic (de aceea prima rundă
neimportantă poate fi folosită pentru măsurare).

Etichetă: **SAFE**. Încredere: **high** pe mecanism, **med** pe valorile δ (profil de rețea presupus).

### 6.2 Disciplina cooldown-ului și a snapshot-urilor vechi

- Nu trimite niciun bid neesențial în ultimele ~600 ms înaintea snipe-ului (un bid respins tot îți ia
  500 ms); reconectarea nu resetează cooldown-ul.
- Snapshot-ul SSE poate fi vechi cu 0–250 ms + rețea ⇒ un rival a putut licita între timp; un snipe
  exact la `seen_high+1` poate primi `BID_TOO_LOW` fără timp de reluare. Adaugă o primă mică
  (ex. +1–2% sau +500) peste high-ul văzut când runda contează.
- Eroarea `BID_TOO_LOW` conține high-ul curent exact ("Bid must exceed current high bid of N",
  `AuctionService.java:185`) — utilă doar ca sondă devreme în rundă (costă un cooldown).

### 6.3 "Cash-ceiling" — bid cu certitudine (exploit de informație)

`GET /leaderboard` întoarce `balance` pentru toți participanții în orice fază (`GameController.java:164-169`,
`ScoringService.java:117`). În AUCTION singura mutație de balanță e plata la închidere
(`AuctionService.java:123`; restul debitărilor sunt contracte, doar în PLAYING). Deci în SEQUENTIAL bid-ul
maxim posibil al rivalului j în runda curentă este exact `balance_j` (dacă j are < 2 magazine).
`bid = max_j balance_j + 1` **câștigă sigur** (bid egal e respins, nu există FALLBACK în SEQUENTIAL).
Folosește-l în endgame, când rivalii eligibili sunt sărăciți (după runda ~8 la N=8, rivalii activi au de
regulă ≤ 20–30k) — fără risc de latență, poți licita oricând în rundă.

Etichetă: **SAFE** (date publice, regulă documentată). Încredere: **high**.

### 6.4 Baiting / price-driving

- Playbot-ul de referință licitează imediat la deschidere `max(f·balanță, high+1)` — dacă cineva a
  licitat X înainte, el licitează X+1 (până la balanță). Practic nu poate fi "momit" pentru că reacționează
  în ms la evenimentul de deschidere.
- Boții reactivi (outbid până la un plafon) pot fi împinși spre plafon licitând sub el și oprindu-te.
  Câștig: fiecare unitate plătită în plus de rival = −1 net worth pentru el (clasamentul e relativ).
  Risc: rivalul se oprește mai devreme și rămâi tu lider la acel preț — acceptabil doar până la un preț
  pe care l-ai plăti oricum (magazinele valorează > cash, deci riscul e consum de cash, nu pierdere netă).

Etichetă: **SAFE** (comportament normal de licitație). Încredere: **med** (depinde de boții reali).

---

## 7. Q6 — Rezoluția la închidere și FALLBACK

Cod (`AuctionService.java:106-148`): bid-urile se parcurg descrescător (`amount desc, timestamp asc`);
se sare peste un ofertant dacă `!isEligible` (nu e participant sau are ≥ maxStores magazine,
`AuctionService.java:221-227`) sau dacă `debitIfAffordable` eșuează (balanță < bid, `:123`);
primul care trece câștigă, cu `FALLBACK` dacă s-a sărit cineva. La plasare se verifică doar balanța
**curentă** și numărul de magazine **deja deținute** (`:179-195`) — nimic nu e rezervat.

### 7.1 SEQUENTIAL: FALLBACK imposibil

Într-o singură rundă deschisă, între plasare și închidere balanța ofertantului nu se poate schimba
(singurul debit în AUCTION e `AuctionService.java:123`; contractele cer PLAYING) și nu poate câștiga alt
magazin. Deci ofertantul maxim e mereu eligibil și solvabil ⇒ `HIGH_BIDDER`. Verificat empiric:
720 runde cu ofertanți aleatori ⇒ 353 HIGH_BIDDER, 367 NO_BIDS, **0 FALLBACK** (`parallel_fallback.py` §C).
Singurele excepții teoretice: DSQ/reset administrativ în timpul rundei.
⇒ **Niciun exploit FALLBACK în modul implicit.** Bid-urile "de rezervă" devreme nu au nicio valoare.

### 7.2 ZONE_PARALLEL: FALLBACK real

- Batch-urile sunt deterministe și cunoscute din LOBBY (`GameService.java:902-940`, zone după id;
  fiecare magazin multi-zonă în prima lui zonă). Harta default (`parallel_fallback.py` §A):
  0 Sandsong [Gazelle Supply, Sandfire, **Malachite**, Ginger]; 1 Flint [Dustveil, Cinder, Heat Haze];
  2 Sandgrouse [Sunstone, White Cliff, **Badlands**, Mirage]; 3 Sunflare [Basalt, Mesquite, Mesa];
  4 Hoopoe [**Addax**, Juniper, Gazelle Water]; 5 Aloe [**Aloe Water**, Duneshade, **Creosote**];
  6 Drywell [Sandgrouse Caravan, Goldsand]; 7 Suncrest [Ashfall, Gazelle Trading].
  **Un batch = (aproape) o zonă** ⇒ 2 magazine din același batch = 2 magazine în aceeași zonă (rău, §8).
- Închiderea: runde în ordinea descrescătoare a high-bid-ului (`AuctionService.java:60-69`).
- Demo reprodus în simulator (`parallel_fallback.py` §B):
  - *cash*: rivalul A (100k) conduce 3 runde cu 60k/45k/35k; noi am pus "floor bids" de 1 la deschidere.
    Close: 60k → A (rămâne 40k); 45k → A nu poate plăti ⇒ **FALLBACK, noi câștigăm Sandfire cu 1**;
    35k → A.
  - *slot cap*: A conduce 30k/25k/20k ⇒ A câștigă primele două (cap 2) ⇒ a treia (Malachite!) ne revine
    cu 1 prin **FALLBACK**.
- Pentru că bid-ul trebuie să depășească high-ul curent la plasare, un "floor bid" trebuie pus **înainte**
  de ofertele mari (imediat la deschiderea batch-ului; 4 runde × 500 ms cooldown = 2 s din 10 s).

MC (`parallel_fallback.py` §D, T=50, 2000 rulări; "floor": none / all = toate rundele / if0 = toate rundele
doar cât avem 0 magazine / best = doar cel mai populat magazin din batch):

| N | rivali | floor | E[NW] | P(DNQ) | E[câștiguri FALLBACK] | E[rank] |
|---|---|---|---|---|---|---|
| 4 | mixed | none | 390,211 | 0 | 0 | 1.40 |
| 4 | mixed | all | 259,323 | 0 | 0.45 | 2.06 |
| 8 | mixed | none | 335,875 | 0 | 0 | 1.97 |
| 8 | mixed | all | 250,200 | 0 | 0.41 | 2.84 |
| 8 | mixed | best | 335,297 | 0 | 0.02 | 1.97 |
| 16 | naive+single | none | 270,620 | 0.022 | 0 | 3.33 |
| 16 | naive+single | if0 | 218,359 | **0.000** | 0 | 3.66 |

Interpretare: floor bids pe toate rundele **strică** valoarea (umpli ambele sloturi ieftin, adesea în
aceeași zonă / batch timpuriu, și pierzi magazinele multi-zonă din batch-urile 2, 4, 5). Sunt utile doar ca
asigurare anti-DNQ (`if0`) în penurie, sau pe **o singură** rundă per batch (`best` ≈ neutru).
Câștigurile FALLBACK sunt rare (≤ 0.45/joc) fiindcă al doilea ofertant e de obicei alt rival.

Alte reguli ZONE_PARALLEL:
- **"Opțiuni gratuite"**: poți conduce în mai multe runde din batch fără să plătești pentru mai mult de
  2 (cap) sau peste cash — ordinea de plată o controlezi prin mărimea bid-urilor (cea mai mare se închide
  prima). Dar în același batch = aceeași zonă ⇒ folosește-o doar ca hedge "1 din k" acceptând riscul de
  a lua 2 în aceeași zonă. **GREY** (comportament documentat în manual, dar poate fi perceput ca bid
  "fantomă"); încredere **high** pe mecanism.
- **Siguranța noastră**: nu conduce simultan în runde a căror sumă > cash dacă nu accepți ordinea
  descrescătoare; altfel câștigi magazinul cel mai scump, nu cel dorit.
- **Provocarea deliberată de FALLBACK la rivali** (să-i faci să câștige altundeva ca să rămână fără
  cash/sloturi): posibil doar împingându-i să plătească mai mult într-o rundă care se închide înainte
  (price-driving, §6.4). Efect mic și nesigur. **SAFE**, încredere **low**.

---

## 8. Q7 — Denial

### 8.1 Al doilea magazin în propria zonă (apărare)

`denial.py`: deținem A în zona Z (pop P), vine B (tot în Z). Cumpărând B, cota noastră devine
`2/(2+k)`; altfel `1/(1+k+q)` + valoarea V_C a altui magazin (k = rivali deja în Z, q = P(un rival ia B)).
Break-even V_C* (denial câștigă doar dacă alternativa valorează mai puțin), T=50:

| P | k | q=0.5 | q=0.67 | q=1 |
|---|---|---|---|---|
| 450 | 0 | 77,980 | 93,856 | 116,970 |
| 450 | 1 | 62,384 | 68,342 | 77,980 |
| 400 | 0 | 69,315 | 83,428 | 103,973 |
| 290 | 0 | 50,254 | 60,485 | 75,381 |

Alternative tipice: monopol 290 = 150,761; jumătate din 400 = 103,973; o treime din 400 = 69,315.
⇒ Denial defensiv bate doar o alternativă împărțită (≤ ~1/3 de zonă), și numai în zonele mari (450/400)
fără alți rivali. MC-ul (`seq_auction_mc.py`, politică "+denial(marginal value)") arată diferențe
**< 2%** (zgomot) față de politica fără denial (ex. N=8 mixed 323,987 vs 319,274; N=8 smart 276,227 vs
279,303). **Nu merită ca strategie țintită.** Pe jocuri lungi cu risc de undercutting (§2, −32% la T=200)
monopolul protejat crește în valoare ⇒ denial devine ceva mai atractiv. Etichetă **SAFE**, încredere **med**.

### 8.2 "2 magazine ca să deții toată zona"

Imposibil pe harta default cu cap 2: toate zonele au 3–4 magazine. Monopolul apare doar dacă celelalte
magazine din zonă rămân nevândute. Etichetă — (ipoteză respinsă, §10).

### 8.3 Atac: intră în zona-monopol a liderului (ofensiv)

Un magazin cumpărat în zona unde liderul are monopol îi ia ~50% (cu operare bună) sau ~40% chiar dacă e
lăsat "mort" (`store_values.py` §4: Ginger 231,680 → 115,840 / 139,561). Pentru clasament contează
diferența față de lider: intrarea în zona lui de 450 dă +115,840 pentru noi și −115,840 pentru el
(swing relativ 231,680), vs un monopol 290 în altă parte (+150,761, 0 pentru el). Dacă liderul e
principalul concurent la locul 1, **atacul îi bate pe ceilalți**; ownership + cash sunt publice, deci
liderul post-licitație e calculabil. Util mai ales pentru slotul #2 în rundele târzii, când magazinele
sunt ieftine. Etichetă **SAFE** (licitație normală), încredere **med**.

---

## 9. Sensibilitate parametrică (rezumat)

| | T=16 | T=50 | T=100 | T=200 | T=500 |
|---|---|---|---|---|---|
| D max contract | 1 | 5 | 10 | 20 | 50 |
| Valoare magazin (monopol Ginger) | **0** | 232k | 529k | 1.06M | 2.67M (D≤10) |
| Raport valoare / cash start | 0 | 2.3× | 5.3× | 10.6× | 26.7× |
| Strategia licitației | 1 magazin la preț minim, anti-DNQ | răbdare + snipe + anti-DNQ | idem | idem; prețul contează relativ mai puțin | idem |
| Capital de lucru 99% (1 / 2 magazine) | – | 20k / 30k | 30k / 60k (D=10) | ≈ ca la 100 cu D=10 | ≈ idem |

| | N=2 | N=4 | N=8 | N=16 |
|---|---|---|---|---|
| Sloturi vs magazine | 4 / 24 | 8 / 24 | 16 / 24 | **32 / 24 (penurie)** |
| E[share] zonă cu 4 magazine | 0.82 | 0.62 | 0.37 | 0.25 |
| Risc DNQ la așteptare pură | 0 | 0 | 0 | 38–100% |
| Câștig politică recomandată vs greedy f=0.8 (E[NW], mixed) | +7% | +22% | +46% | +67% |

Notă: pe T=20–29 D=2 (c_eff = 2c) ⇒ profit/cap/tick ≈ 5.0; pe T=30–39 D=3 ⇒ ≈ 8.5 (`short_games.py`).
Dacă organizatorii schimbă `maxContractDurationFraction` (în meciul de test al echipei a fost 0.25),
pragurile se mută: livrări posibile iff `floor(T·frac) ≥ 2`.

---

## 10. Catalogul strategiilor / exploit-urilor

| # | Nume | Mecanism (manual / Java) | Impact cuantificat (script) | Când se aplică | Riscuri / contra-joc | Etichetă | Încredere |
|---|---|---|---|---|---|---|---|
| S1 | Răbdare + preferință pentru magazine valoroase | Ofertă > cerere pt N≤12; ordine aleatorie (`GameService.java:493,890`) | N=8 mixed: E[NW] 319k vs 219k greedy; P(1) 36% vs 8% (`seq_auction_mc.py`) | SEQUENTIAL, N≤12 | Rivali la fel de răbdători ⇒ câștig mai mic (smart: 278k vs 207k) | SAFE | med |
| S2 | Fereastră anti-DNQ + răspuns la penurie | DNQ clasat sub toți (manual "FINISHED") | N=16: DNQ 2–3% vs 38–100% la așteptare pură | N≥12 sau rivali răbdători | Plătești scump magazinul de "salvare" | SAFE | high |
| S3 | Sniping la final, δ calibrat | Deadline fix, lider nu poate ridica, SSE 250 ms (`AuctionService.java:187,209`; `SimulationEngine.java:224`) | P(win vs reactiv) 0.99 la δ optim vs ~0 la δ≥300 ms (localhost) (`snipe_timing.py`) | Ambele moduri | Rețea necunoscută ⇒ calibrează; vs alți snipers = sigilat | SAFE | high |
| S4 | Cash-ceiling bid (certitudine) | `/leaderboard` public (`ScoringService.java:117`); balanța fixă în rundă | Câștig garantat la `max cash rival eligibil + 1` | SEQUENTIAL, endgame | Doar când e sub plafonul nostru | SAFE | high |
| S5 | Țintește multi-zonă (Malachite, Badlands, Addax, Aloe Water, Creosote) | Clienți din fiecare zonă servită, raft comun (`SimulationEngine.java:383-469`) | 2.0–2.5× un magazin single-zone la aceeași concurență (`store_values.py`) | Mereu | Toată lumea le vrea ⇒ concurență | SAFE | high |
| S6 | Ignoră shelf-ul în evaluare | Raftul nu leagă la p* (`store_values.py` §1b) | Niciun magazin legat de raft la p≈44 | Harta default, prețuri ≥ ~44 | Hărți custom cu raft mic | SAFE | high |
| S7 | Păstrează ~20k (1 magazin) / ~30k (2) | Contracte preplătite (`ContractService.java:109`) | K=20k ⇒ 100%; K=500 ⇒ 70% (`working_capital.py`) | T=50 | Operator mai slab are nevoie de mai mult | SAFE | high |
| S8 | T<20 ⇒ bid minim pe 1 magazin | D max=1 ⇒ zero livrări (`ContractService.java:83-85`) | Patient 98.5k NW vs greedy 41.5k (`seq_auction_mc.py`, `short_games.py`) | T<20 (cu frac=0.1) | – | SAFE | high |
| S9 | Floor bids la deschiderea batch-ului (FALLBACK) | Fără rezervare cash/slot între runde deschise (`AuctionService.java:60-69,115-133,179-195`) | Demo: magazin cu 1; MC: ≤0.45 FALLBACK/joc, NW −25% dacă pe toate rundele; anti-DNQ 2.2%→0 (`parallel_fallback.py`) | Doar ZONE_PARALLEL | 2 magazine în aceeași zonă; sloturi umplute devreme | SAFE (documentat în manual) | high (mecanism) / med (valoare) |
| S10 | Conducere în mai multe runde, plătești max 2 ("opțiuni gratuite") | Idem; ordine de închidere după high bid | Demo B (cap variant) | ZONE_PARALLEL | Aceeași zonă; poate fi văzut ca bid fantomă | GREY | high (mecanism) |
| S11 | Price-driving / baiting boți reactivi | Bid-uri incrementale | Fiecare unitate împinsă = −1 NW rival | Rivali reactivi | Rămâi lider neintenționat | SAFE | med |
| S12 | Intrare în zona-monopol a liderului | Cote egale între magazine deținute; magazin "mort" tot ia ~40% | Swing relativ ~232k vs 151k alternativă (`store_values.py` §4) | Slot #2, runde târzii, lider identificabil | Valoare absolută mai mică pentru noi | SAFE | med |
| S13 | Denial defensiv (al 2-lea în propria zonă) | Idem | Break-even 50–117k; MC < 2% diferență (`denial.py`, `seq_auction_mc.py`) | Zone 450/400 fără rivali, T lung | Pierzi un monopol în altă parte | SAFE | med |

Nicio strategie din listă nu e DSQ-RISK: toate folosesc endpoint-uri publice, cu rate-limit respectat
și comportament explicit descris în manual. Un singur avertisment: **nu** încercați să ocoliți cooldown-ul
cu mai multe chei/echipe sau să coordonați echipe (asta ar fi DSQ-RISK, dar nu e propus aici).

---

## 11. Ipoteze respinse

1. **"Shelf capacity, nu populația, e constrângerea."** Fals pe harta default: cererea optimă (≈0.49·P/n)
   e sub raft la toate magazinele; raftul leagă doar la prețuri sub ~22 (single-zone)
   (`store_values.py` §1b).
2. **"Un magazin valorează cât ~250 u × 12–15 marjă."** Ordin de mărime corect, mecanism greșit: volumul
   optim e 108–394 u/tick (depinde de populație), marja ~21.5; valori 114k–400k (monopol, T=50).
3. **"Capitalul de lucru e constrângerea dominantă."** Parțial fals: saturează la 20–30k; chiar cu 500
   rămași faci 70% din profit. Constrângerea dominantă e **cash-ul în licitație** (bid ≤ balanță), nu
   finanțarea operațiunilor (`working_capital.py`).
4. **"Bid-urile de rezervă / FALLBACK pot fi exploatate în SEQUENTIAL."** Fals: 0 FALLBACK în 720 runde;
   imposibil din cod (`AuctionService.java:123` singurul debit în AUCTION).
5. **"Merită să cumperi 2 magazine în aceeași zonă ca s-o deții toată."** Imposibil (zone de 3–4 magazine,
   cap 2); denial-ul defensiv aduce < 2% în MC.
6. **"Cumpără devreme ca să nu rămâi fără magazin."** Fals pentru N≤11 (ultimele runde sunt gratuite) —
   greedy f=0.8 pierde 7–40% din NW (crește cu N: N=2 −7%, N=4 −18%, N=8 −31…−39%); adevărat doar sub penurie (N≥13), și chiar atunci all-in devreme e prost
   (N=16 greedy: rank 11.6 cu all-in vs 1.8 cu σ=0.3).
7. **"Un rival slab în zonă e aproape ca un monopol."** Fals la T=50: chiar un magazin niciodată aprovizionat
   ia ~40% din clienți (rating-ul scade doar 0.04/tick); abia la T=200 ajunge la podea (0.5).
8. **"Ordinea licitației se poate prezice din ordinea hărții."** Fals în SEQUENTIAL (HashSet cu hash de
   identitate). Adevărat în ZONE_PARALLEL (batch-uri deterministe pe zone).
9. **"Un D mai scurt e mai bun când ai puțin cash."** Fals la T=50: D=5 bate D=3/D=2 chiar la K=1k.

---

## 12. Limitări

- Modelul de licitație e stilizat (faza engleză convergentă cu incremente +1, arhetipuri de rivali inventate);
  boții reali din competiție sunt necunoscuți. Concluziile calitative (răbdare, anti-DNQ, snipe, multi-zonă)
  au fost stabile în toate mixurile; valorile numerice nu.
- Valorile post-licitație presupun cote egale (ratinguri egale, prețuri simetrice); războaiele de preț
  (domeniul altui agent) pot muta mult cotele pe jocuri lungi (§2).
- Costul marginal al furnizorului e presupus 18 (c=22 ⇒ ×0.78 la T=50). Cu 16 magazine operate optim,
  cererea totală (~1.3k u/tick) depășește ușor capacitatea ieftină (593@18 + 621@19).
- Profilurile de rețea pentru sniping sunt presupuse; trebuie măsurate pe serverul competiției.
- Toate cifrele sunt pe harta default; scripturile încarcă harta din YAML, deci se pot re-rula pe alta
  (`common.py: CONFIG_DIR`).
