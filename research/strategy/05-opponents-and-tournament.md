# 05 — Modelarea adversarilor, teoria licitației și tournament harness

Autor: research agent #5 (opponent modeling / game theory / tournament).
Cod: `research/strategy/scripts/tournament/` (rulează pe simulatorul validat `sim-ref`).
Toate cifrele de mai jos sunt din simulator (50 ticks, 100k cash, max 2 magazine, harta Default:
8 zone, 24 magazine, 7 furnizori) dacă nu e specificat altfel. ~19.000 de jocuri simulate în total.

---

## TL;DR

1. **Un magazin valorează mult mai mult decât plătește oricine pe el.** Profit brut realizat per magazin
   în 50 ticks: ~35–40k când toate cele 24 sunt deținute (16–24 echipe), ~55–75k la 8 echipe,
   până la ~120k când rivalii sunt naivi (multe zone rămân monopol). Prețul mediu plătit: 13–30k.
2. **Licitația e decisă de oferta vs. cererea de sloturi**: `2 × echipe_active` vs. 24 magazine.
   Sub 12 echipe serioase există surplus → răbdarea câștigă (cap = `V − V_alternativ`, prețuri ~0–10k).
   Peste → raritate → riscul de **DNQ** (rank sub toți) domină; primul magazin trebuie *securizat*.
3. **Deadline-ul nu se prelungește** și un schimb de oferte durează ~0.7 s ⇒ ~14 schimburi/rundă.
   28% din rundele disputate (field "sharks", 8 echipe) sunt decise de deadline, nu de valoare.
   Pași mici ⇒ pierzi magazine pe care le valorai mai mult; **sniping** (ofertă la ~450 ms înainte
   de deadline) câștigă ieftin. Pași *time-aware* sunt obligatorii ca apărare.
4. **Botul de referință (playbot) se autoelimină**: balanța lui e 0 în AUCTION (bug) → licitează 1;
   după prima ofertă acceptată nu mai licitează niciodată (`pendingBids` nu scade) → dacă e depășit
   ⇒ DNQ; cu flag-urile implicite (`--contract-dur 20` > cap 5) **nu semnează niciun contract și nu
   setează preț** ⇒ „dead store". Confirmat pe server real: `scripts/.run/results/20261205-115103.json`
   (3 playbots cu scor 99.999 = magazin cumpărat cu 1, zero vânzări).
5. **Clasament tournament (robustețe pe 9 configurații: 3 field-uri × {8,16,24} echipe)**:
   `adaptive_snipe` (rank mediu 2.68, DNQ max 2%) > `value` (2.89, DNQ max 15%) > `adaptive_inc` (2.98)
   > `adaptive` (3.34) > `value_aggr` (3.50) > `sniper` (3.86, dar **100% DNQ** în field rar) >
   `monopoly` (4.74, 100% DNQ în field rar). Overbidders/bigzone/LLM/naive mult sub.
6. **Exploit SAFE nou, validat**: când raftul va fi gol în tick-ul următor, setează prețul ≥ prețul de
   rezervare ⇒ cerere „willing" = 0 ⇒ **nicio penalizare de stockout** (manualul: „no willing demand →
   zero adjustment"). Plus „scarcity price" când stocul < cerere. +0.5k…+4.3k NW în toate cele 6
   configurații testate (seeds pereche).

---

## 1. Lecții din agent-match logs (duel LLM vs LLM, „Twin Dunes")

Setup (organizer.md): 2 zone (North 400, South 300), 5 magazine (Crossroads servește ambele zone),
3 furnizori (Cheap 18/250, Mid 20/350, Deep 23/600), 16 ticks × 30 s, runde de 60 s,
`maxContractDurationFraction=0.25` → contracte de max 4 ticks. Rezervare = 3 × 20.33 ≈ 61.

### Ce s-a întâmplat
| | Alpha | Beta |
|---|---|---|
| Magazine | North Gate (7.000, runda 1), Southwell (**100**, runda 4) | Crossroads (13.000, cel mai bun, 2 zone), South Rim (6.000) |
| Cash după licitație | 92.900 | 81.000 |
| Preț de vânzare | 38 → 40 → 36 → 33 → 39 | 38 → 41 → 46 (endgame) → 40 |
| Contracte | 12 semnate, **6 anulate** | 9 semnate, 1 anulat |
| Revenue total | 80.867 | 108.999 |
| **Scor final** | **101.901** (+9.0k față de post-licitație) | **117.885** (+36.9k) |

Cheltuiala pe contracte a fost aproape identică (Alpha ~73.6k, Beta ~72.3k, derivat din
`revenue − Δbalance`) — diferența e integral în eficiență.

### Greșeli care au costat (Alpha)
- **Războiul pe coada furnizorului ieftin**: oferte 19→22 pe Cheap Drill (250 cap) contra lui Beta;
  contractele au stat QUEUED, au fost anulate → **6 anulări ≈ 8.3k pierduți în penalizări de 20%**
  (ex. balanța a sărit 89.496 → 100.376 = refund 80% din 13.600).
- **3 ticks cu zero revenue** (ticks 8–10, revenue blocat la 42.180) + rating în scădere (2.89).
- Trecut pe Deep Drill (23) → marjă comprimată; apoi **supra-aprovizionare** la final (836 unități
  sosite vs ~616 cerere) → reduceri de preț la 33–36.
- `GET /contracts` și `GET /contracts/me` nu există (405) — contractele vin doar prin SSE.

### Ce a funcționat (Beta)
- A plătit cel mai mult pentru cel mai bun magazin (Crossroads, 2 zone, 700 pop) — corect.
- A **evitat furnizorul disputat** (Mid la listă 20 când Cheap era plin), a eșalonat contractele
  „puțin sub cerere ca să golească bufferul", a crescut prețul la 41 când era supply-limited.
- Endgame corect: ultimul tick maximizează `(p − 18) × cerere(p)` deoarece stocul rămas valorează 18.

### Lecții generale (confirmate și în sim)
- **Când rivalii ating cap-ul de 2 magazine, restul magazinelor se vând la ~minim** (Southwell la 100;
  Northwind a rămas nevândut ⇒ North împărțit doar între 2 magazine). Urmărește `owners` public.
- Contract de durată `d` livrează `d−1` ori ⇒ cost efectiv = listă × d/(d−1) (×1.25 la default).
- Agenții LLM reacționează în **10–15 s** (log-uri). În jocul default (ticks de 2 s, runde de 10 s)
  un agent LLM-in-the-loop poate acționa la ~5–7 ticks și ~1 ofertă/rundă ⇒ e lent, previzibil,
  nu poate răspunde la snipe.
- Prețurile alese de LLM-uri: ~0.6 × rezervare (38–41), aproape de optimul de profit.

---

## 2. Arhetipuri de rivali

| Arhetip | Licitație | Preț | Aprovizionare | Cum îl exploatăm | Pondere estimată |
|---|---|---|---|---|---|
| **Playbot default** (flag-uri neschimbate) | bug balance=0 ⇒ licitează `high+1` (1, 2…); se oprește după prima ofertă acceptată | nu setează niciodată (preț 0) | `contract-dur 20` > cap ⇒ 400 la toți furnizorii ⇒ **niciodată stoc** | Orice ofertă > 1 îl scoate definitiv (DNQ). Magazinul lui, dacă îl ia, e „dead store": rating 3.0 → ~1.0 (−0.04/tick), fură clienți fără să vândă → evită zonele lui sau ia tu magazinul | 15–25% |
| **Playbot cu `--contract-dur 5`** | idem | `int(23×margin)` = 27 (furnizorul 0 = Amber 23) | 1 contract de 10 u/tick la Amber | Practic dead store cu rating care scade (fulfillment ~10%) | 5–10% |
| **Playbot reparat / tuned** (`naive_retry`) | `frac × balance` (30–50k) până obține 1 magazin | listă × margin | contracte fixe | Supraplătește (30–50k) și pierde bani (NW 45–80k în sim). Lasă-l să cumpere devreme: îi consumă cererea | 10–15% |
| **Bot heuristic scris cu LLM** (`value_nopatience`, `bigzone`) | valoare ~ populație, fără model de „așteptare"; plătește 45–70k | profit-max sau undercut | rezonabilă | Winner's curse: plătesc ~V. Nu concura pe primele runde cu ei; în surplus magazinele rămase vin ieftin | 25–35% |
| **Overbidder** | 50–60% din balanță pe primele 2 magazine | profit-max −2 | rezonabilă, dar cash puțin | Îl lași să câștige; rămâne fără capital de lucru | 5–10% |
| **Agent LLM live** | lent (2–4 s latență + gândire), sărituri mari (+35%), plafon ~20–35k | ~0.6 × R | contracte la +1 peste listă, acționează la câțiva ticks | Snipe în ultimele 450 ms: nu poate răspunde. Gol de stoc între acțiuni | 0–10% |
| **Bot puternic** (value/adaptive/sniper) | valoare + răbdare + deadline | profit-max cu atenție la rating | bună | Tracker + nu intra în războaie de cap; ia magazinele lăsate de ei | 10–20% |
| **Mort / DNS** | nu se conectează sau nu câștigă nimic | — | — | Nimic; contează doar că reduce cererea de sloturi | 5–10% |

**Mix plauzibil** (hackathon cu bot-uri scrise asistat de LLM, multe pornind de la playbot):
~30% playbot (variante), ~30% heuristici LLM-coded medii, ~10% agresivi, ~15% puternici,
~5–10% LLM-live, ~5–10% morți. Field-ul `mixed` din harness modelează exact asta.
Numărul de echipe e necunoscut (House Management suportă până la 30) — testăm 8/16/24.

---

## 3. Teoria jocului pentru licitație

### 3.1 Cât valorează un magazin
`V ≈ v_c × clienți_marginali × ticks` cu `v_c ≈ 8–10` profit/client/tick (preț ~40–44, cost efectiv
~22.5–30, cerere 1.5 × (1 − p/65.6)). Clienți marginali = populația zonei × (cota după − cota înainte)
unde rivalii viitori din zonă se estimează cu `p_own = sloturi_rămase / magazine_rămase`.
Realizat în sim (profit brut/magazin, echipe „smart"):

| Field / echipe | 8 | 16 | 24 |
|---|---|---|---|
| naive_heavy | 117k (doar ~5 magazine vândute/joc!) | 79k | 54k |
| mixed | 73k | 33k | 38k |
| sharks | 58k | 39k | 38k |

### 3.2 Surplus vs. raritate (factorul decisiv)
- **Surplus** (`2 × echipe_active < magazine`): e o licitație engleză secvențială cu ofertă mai mare
  decât cererea ⇒ prețurile **scad** pe parcurs (declining-price). Willingness-to-pay corect =
  `V(acesta) − V(ce obțin așteptând)`, unde `V_alt` = valoarea celui de-al `(sloturi_rivali+1)`-lea cel
  mai bun magazin rămas. Rezultat: patient bidders plătesc 3–10k și câștigă.
- **Raritate** (`2 × echipe_active ≥ magazine_rămase`): DNQ = clasificare sub toți ⇒ catastrofal.
  În field `sharks` cu 24 echipe, `sniper`, `monopoly`, `value_cheap` termină **100% DNQ**.
  Regula robustă: **securizează primul magazin** (cap până la ~0.85 V) când
  `magazine_rămase_după_runda < sloturi_deschise_ale_rivalilor_„puternici" + 2`, unde „puternic" =
  rival văzut conducând/câștigând la ≥ 50% din capul nostru răbdător (observabil public din
  evenimentele `auction`). Al doilea magazin: mereu răbdător.
- **Rivalii la cap (2 magazine) ies din joc**: numără-i (`zone-stats`/`game/state` owners) — fiecare
  rival capped scade cererea cu 2 și ieftinește rundele următoare.

### 3.3 Winner's curse — când îi lași pe alții să ia magazinele devreme
Overbidder-ii plătesc ~60–75k pentru magazine de ~35–75k ⇒ NW 100–150k, rank 6–8 din 9.
Când (a) ești în surplus și (b) rivalul plătește > `V − V_alt`, **lasă-l**: îți scade concurența
pentru restul rundelor și își blochează cash-ul de aprovizionare. Excepție: magazine cu valoare de
monopol (zonă cu 3 magazine dintre care celelalte sunt deja nevândute/ale tale) — acolo merită plătit.

### 3.4 Mecanica deadline-ului
- Fără prelungire; poll la 250 ms; cooldown 500 ms; latență rețea. Un schimb ofertă→răspuns ≈ 0.7 s.
- Pași fixi mici (8%) nu ajung la cap în 10 s (≈90 pași de la 50 la 50k) ⇒ runda o câștigă cine
  e lider la deadline, nu cine valorează mai mult. `value_slow` (pași mici) câștigă ieftin în
  field-uri slabe tocmai din cauza asta, dar e DNQ 25% în field rar.
- **Time-aware stepping**: `step = max(pas_de_bază, (cap − high) / (timp_rămas / 0.7 s))` — garantează
  că ajungi la cap înainte de deadline (comportament de proxy bidding).
- **Snipe** la `deadline − 450 ms`: rivalul are nevoie de ≤250 ms (poll) + 2 × latență + cooldown liber
  ca să răspundă ⇒ de obicei nu poate. Agenții LLM nu pot niciodată.
- **Plafonul de afordabilitate**: ofertele trebuie să fie ≤ balanță; `GET /leaderboard` dă balanța
  tuturor (și în AUCTION) ⇒ niciodată nu e nevoie să oferi peste `max(balanța rivalilor cu sloturi) + 1`,
  iar o ofertă de `richest+1` e câștig garantat.

### 3.5 ZONE_PARALLEL
Ofertele din runde paralele **nu rezervă** cash/sloturi; închiderea e în ordinea descrescătoare a
ofertelor cu fallback. În sim (FFA, 150 jocuri): `naive_retry` câștigă 2 magazine în loc de 1 și
termină cu NW 6.6k; overbidder-ul ~100k. Pentru noi: pune oferte mici de rezervă în toate rundele
paralele — câștigă prin `FALLBACK` când liderii sunt capped/fără bani. `adaptive_snipe` și `sniper`
domină (rank 1.9 / 1.6).

---

## 4. Rival tracker (design + validare)

Fișier: `tracker.py` (`RivalTracker.observe(ctx)` o dată pe tick, înainte să re-prețuim).

| Ce deducem | Din ce | Precizie |
|---|---|---|
| revenue/tick per echipă | Δ `totalRevenue` (leaderboard) | exact |
| cheltuială pe contracte − refund-uri | `revenue − Δbalance` (singurele fluxuri de cash în PLAYING) | exact (identitate contabilă) |
| stoc + valoare contracte vii | `score − balance` | exact |
| „dead store" / stockout total | Δrating == −0.04 exact (cerere > 0, vânzări 0), 3 ticks la rând | TP 363, FP 22, FN 0 (30 jocuri) |
| preț mediu ponderat al zonei z | magazinul NOSTRU single-zone din z: `avg = p / (1 − (Δr − f)/0.05)`, `f` (fulfillment) îl știm exact | exact când avem vânzări și ≥2 vânzători |
| prețul unui rival (single-zone, zonă cu avg cunoscut) | `p = avg × (1 − (Δr − f)/0.05)`, `f ∈ [−0.04, +0.004]` ales a.î. `p × vândut(p, f)` = revenue-ul echipei | median eroare 0, 83% în ±1, p90 7.8 |
| prețul unui rival singur în zonele lui | Δr = f pur ⇒ fill cunoscut ⇒ inversăm revenue-ul | idem (rădăcina cea mai apropiată de estimarea anterioară) |

Acoperire actuală: 13% din (magazin rival × tick) — limitată de faptul că trebuie să avem un magazin
single-zone în aceeași zonă. **Extensie recomandată** (nu implementată): estimator comun pe fereastră
de 3–5 ticks — prețurile sunt setări persistente, deci necunoscutele sunt puține (1 preț/magazin) iar
ecuațiile multe (1 revenue/echipă/tick + 1 Δrating/magazin/tick); coordinate-descent pe grilă 20..65.

**Cum îl folosim pentru preț:**
- `avg_zonă` cunoscut ⇒ știm exact cât ne costă/aduce în rating fiecare unitate de preț față de medie.
- Rival cu stockout (Δr < 0 din fulfillment) ⇒ nu are marfă: putem urca prețul fără pierdere de clienți
  (clienții se împart după rating, nu după stoc) — și ratingul lui scade, deci cota noastră crește.
- Dead store detectat ⇒ cota lui scade cu 0.04/tick; recalculează cererea în zonă.
- Cheltuiala pe contracte a rivalului ⇒ volumul lui viitor (`spend / (listă × durată)`); o scădere
  bruscă = iese din joc / rămâne fără cash.
- În AUCTION: balanța din leaderboard = plafonul exact al ofertei fiecărui rival.

---

## 5. Tournament harness — rezultate

### 5.1 Setup
- Motor: `sim-ref` (economic + licitație validate față de Java). Licitația rulează pe ceas virtual
  cu pas de 50 ms; fiecare echipă vede snapshot-ul broadcast la poll (250 ms) după latența ei
  (30–150 ms; LLM 1.5–4 s + 2.5 s „gândire"), oferta ajunge după aceeași latență (+ jitter ±25 ms),
  cooldown 500 ms impus de motor. PLAYING: fiecare echipă acționează o dată pe tick, ordine aleatoare.
- Strategiile văd doar ce vede un bot real (leaderboard, zone-stats, suppliers cu `usedCapacity`
  doar ACTIVE, propriile magazine/contracte). Rank = clasament de competiție (neclasificați, apoi DNQ).
- PROBE = strategia testată ocupă 1 loc într-un field fix; **aceleași seed-uri pentru toate probe-urile**
  (common random numbers ⇒ comparații pereche). 80 jocuri/probe/configurație.
- Toate strategiile „smart" folosesc același Operator (aprovizionare + preț), ca să comparăm licitația.

### 5.2 Strategii (plug-ins)
| Nume | Descriere |
|---|---|
| `naive_default`, `naive_dur5`, `naive_tuned` | clone fidele ale playbot-ului Go (cu bug-uri), flag-uri diferite |
| `naive_retry`, `naive_retry_rich` | playbot „cum a vrut autorul" (= `HeuristicBot` din sim-ref): `frac × balance` până la 1 magazin |
| `llm` | agent LLM live: lent, sărituri mari, plafon ~pop × 10 × ticks × 0.35, preț 0.6 R, acționează la 4 ticks |
| `overbid` | până la 55% din balanță pe primele 2 magazine |
| `bigzone` (c) | top-8 magazine după populație, până la 40k, undercut 8 |
| `monopoly` (b) | doar magazine cu ≤0.9 rivali așteptați în zonă (cap 0.75 V); altfel oferte simbolice |
| `value` (d) | `0.6 × (V − V_alt)`, rezervă 15k/slot, time-aware incremental |
| `value_nopatience`, `value_aggr`, `value_cheap`, `value_slow` | variante (fără răbdare / shade 0.85 / 0.45 / pași mici) |
| `sniper` (e) | ca `value`, dar ofertă `high + 3%` la `deadline − 450 ms` |
| `adaptive` / `adaptive_inc` / `adaptive_snipe` | `value` + securizarea primului magazin la raritate + plafon `richest+1`; intrare târzie (ultimele 3 s) / incremental / snipe |
| `adaptive_snipe_sa` | `adaptive_snipe` + preț stock-aware (exploit-ul din §6) |

### 5.3 Robustețe (9 configurații: {naive_heavy, mixed, sharks} × {8, 16, 24} echipe, 80 jocuri fiecare)
| # | Strategie | media rank-urilor medii | cel mai prost rank mediu | DNQ max | NW mediu |
|---|---|---|---|---|---|
| 1 | **adaptive_snipe** | **2.68** | 8.79 (sharks-24) | **2%** | 226.054 |
| 2 | value | 2.89 | 7.12 | 15% | 216.382 |
| 3 | adaptive_inc | 2.98 | 6.08 | 1% | 210.772 |
| 4 | adaptive | 3.34 | 8.86 | 2% | 217.547 |
| 5 | value_aggr | 3.50 | 6.08 | 0% | 196.817 |
| 6 | sniper | 3.86 | **18.79** | **100%** | 225.584 |
| 7 | monopoly | 4.74 | **19.21** | **100%** | 221.877 |

`adaptive_snipe_sa` vs `adaptive_snipe` (seeds pereche, 6 configurații 8/16 echipe): mai bun în toate 6,
+0.5k…+4.3k NW, rank 3.50→3.29 (sharks-8), 2.39→2.10 (sharks-16).

### 5.4 Tabele selectate (probe seat only)

**mixed, 8 echipe** (cel mai probabil scenariu local)

| # | strategie | NW mediu | std | rank | win % | DNQ % | plătit |
|---|---|---|---|---|---|---|---|
| 1 | sniper | 283.391 | 62.361 | 1.81 | 52 | 0 | 3.952 |
| 2 | adaptive_snipe | 283.173 | 62.326 | 1.82 | 51 | 0 | 4.170 |
| 3 | adaptive | 278.278 | 63.598 | 1.90 | 50 | 0 | 6.210 |
| 4 | monopoly | 277.123 | 53.758 | 1.77 | 48 | 0 | 162 |
| 5 | value | 276.847 | 59.247 | 1.84 | 54 | 0 | 9.108 |
| 6 | value_aggr | 262.077 | 53.594 | 1.90 | 48 | 0 | 50.352 |
| – | value_nopatience* | 238.757 | 56.778 | 2.20 | 45 | 0 | 66.819 |
| – | bigzone* | 233.306 | 51.939 | 2.30 | 35 | 0 | 43.259 |
| – | overbid* | 196.209 | 55.068 | 3.52 | 12 | 0 | 69.696 |
| – | llm* | 175.902 | 32.929 | 3.80 | 8 | 0 | 2.826 |
| – | naive_default* | 100.000 | 0 | 6.90 | 0 | 100 | 0 |
| – | naive_retry* | 68.458 | 5.102 | 5.50 | 0 | 0 | 30.000 |

\* din rularea anterioară cu 40 jocuri/probe (aceeași configurație).

**sharks, 16 echipe**

| # | strategie | NW mediu | rank | win % | DNQ % | plătit | magazine |
|---|---|---|---|---|---|---|---|
| 1 | adaptive_snipe | 163.334 | 2.39 | 32 | 0 | 18.507 | 2.00 |
| 2 | sniper | 157.137 | 3.39 | 31 | 8 | 13.498 | 1.76 |
| 3 | value_aggr | 130.397 | 5.06 | 2 | 0 | 64.255 | 2.00 |
| 4 | adaptive | 128.472 | 6.41 | 2 | 2 | 49.760 | 1.88 |
| 5 | value | 125.601 | 6.04 | 1 | 1 | 47.816 | 1.94 |
| 6 | adaptive_inc | 124.761 | 6.08 | 1 | 1 | 49.991 | 1.94 |
| 7 | monopoly | 112.071 | 12.10 | 9 | 79 | 1.250 | 0.31 |

**sharks, 24 echipe** (raritate maximă — aici răbdarea omoară)

| # | strategie | NW mediu | rank | DNQ % | plătit | magazine |
|---|---|---|---|---|---|---|
| 1 | value_aggr | 119.638 | 5.15 | 0 | 68.118 | 2.00 |
| 2 | adaptive_inc | 119.212 | 5.79 | 0 | 45.143 | 1.75 |
| 3 | value | 118.957 | 7.12 | 15 | 39.178 | 1.43 |
| 4 | adaptive_snipe | 110.706 | 8.79 | 0 | 29.703 | 1.00 |
| 5 | adaptive | 110.436 | 8.86 | 0 | 30.025 | 1.01 |
| 6 | sniper | 100.000 | 18.79 | 100 | 0 | 0 |
| 7 | monopoly | 100.000 | 19.21 | 100 | 0 | 0 |

(Punct slab cunoscut al `adaptive_*`: în raritate extremă securizează doar primul magazin; al doilea
rămâne răbdător ⇒ 1 magazin. Next step: securizare și pentru al doilea când `strong_rival_slots`
rămâne > magazine rămase.)

**mixed, 24 echipe**: monopoly 181k (rank 1.26) > sniper 173k (2.49, 5% DNQ) > adaptive_snipe 163k
(2.54) ≈ value 163k (1.91) > adaptive 143k > value_aggr 124k (6.08).

**Free-for-all 9 arhetipuri (150 jocuri, SEQUENTIAL)**: monopoly 220k (rank 2.66) > adaptive_snipe 210k
(3.17) > value 205k (3.31) > sniper 203k (3.46) > value_nopatience 180k (4.73) > llm 171k (5.43) >
bigzone 157k (6.02) > overbid 139k (7.23) > naive_retry 51k (9.00).
**FFA ZONE_PARALLEL**: adaptive_snipe 257k (1.91) ≈ sniper 252k (1.60) > monopoly 199k > value 175k >
llm 172k > value_nopatience 161k > bigzone 129k > overbid 101k > naive_retry 6.6k.

### 5.5 Concluzii din tournament
1. Field-urile naive lasă multe magazine nevândute ⇒ **orice bot competent câștigă**; diferența o fac
   magazinele de monopol și prețul plătit.
2. Plata contează 1:1 în NW; overbidding-ul (60–75k) e cea mai mare pierdere evitabilă.
3. Sniping + răbdare e optim în surplus; **securizarea primului magazin** e obligatorie în raritate.
   `adaptive_snipe` combină ambele și e cea mai robustă — recomandare de bază pentru botul nostru.
4. Agenții LLM live pierd din cauza lentorii (aprovizionare cu goluri), nu a deciziilor.

---

## 6. Exploits / avantaje (etichetate)

| # | Exploit | Etichetă | Încredere | Note |
|---|---|---|---|---|
| E1 | **Preț ≥ rezervare când raftul va fi gol** (ticks 1 înainte de prima livrare, goluri de supply) ⇒ cerere willing 0 ⇒ fără penalizare −0.04/tick; „scarcity price" când stoc < cerere | **SAFE** | mare (regulă explicită în manual + sim) | +0.5…4.3k NW. Setează prețul ≥ R încă din AUCTION, coboară-l când sosește prima livrare |
| E2 | **Snipe la deadline − ~450 ms** | SAFE | mare | Deadline-ul nu se prelungește (manual). Calibrează pe latența reală măsurată |
| E3 | **Plafon `richest_rival_balance + 1`** din `GET /leaderboard` în AUCTION | SAFE | mare | Ofertele trebuie să fie afordabile; ofertă garantat câștigătoare fără a plăti mai mult |
| E4 | **Rivali capped** (2 magazine) nu mai pot licita ⇒ magazinele rămase pentru ~1–500 | SAFE | mare (log real: Southwell la 100) | Ține evidența owners |
| E5 | **Scoaterea playbot-urilor**: orice ofertă > a lor după prima lor ofertă acceptată ⇒ DNQ pe viață | SAFE | mare (cod + log real) | Nu cere acțiune specială — se întâmplă natural |
| E6 | **Evită zonele cu dead stores** sau ia magazinul înaintea playbot-ului (licitând 2) | SAFE | medie | Un dead store fură ~30% din clienții zonei pe durata jocului (rating 3→1) |
| E7 | **ZONE_PARALLEL: oferte de rezervă** în toate rundele paralele ⇒ câștig prin FALLBACK | SAFE | mare (regulă documentată) | Verifică `winOutcome` și `GET /game/state` |
| E8 | **Ocuparea capacității furnizorului ieftin** (Sandfire 18, 593/tick) cu contracte ACTIVE lungi + ofertă listă+1 | SAFE | medie | ACTIVE nu poate fi deplasat; rivalii plătesc 22–24. Ai nevoie oricum de volum |
| E9 | **Rival tracker** (prețuri/stocuri/cash ale rivalilor din date publice) | SAFE | mare | Doar date publice, rata de request-uri neglijabilă (SSE) |
| E10 | **„Blocker store"**: magazin cu preț ≥ R și fără stoc păstrează rating 3.0 la nesfârșit (willing 0 ⇒ zero ajustare) și ia cotă din clienții rivalului din zonă | **GREY** | mare pe mecanică, mică pe utilitate | Legal după reguli, dar anti-competitiv și ne costă un slot; util doar ca armă relativă contra liderului. Inversul: **detectează-l** (rating constant + revenue 0) |
| E11 | Spam de oferte peste rate limit / reconectări SSE ca să obții snapshot-uri mai dese | **DSQ-RISK** | — | Nu face; 429 + posibil DSQ. Cooldown-ul de 500 ms se consumă oricum |
| E12 | Orice manipulare a altor echipe (chei API, nume afișate confuze, impersonare) | **DSQ-RISK** | — | Interzis implicit |

Am verificat explicit că NU există exploit de scor la final: contractele vii valorează refund-ul cu
penalizare de 20% (pierdere), stocul valorează prețul minim de furnizor 18 < cost efectiv ≥ 22.5.

---

## 7. Recomandări concrete pentru botul nostru
1. Licitație: implementează `adaptive_snipe` (valoare marginală pe zone, `V − V_alt` în surplus,
   securizarea primului magazin în raritate, snipe la ~450 ms + plafon `richest+1`, ține evidența
   rivalilor capped și a celor „puternici").
2. Măsoară latența reală (RTT bid) în LOBBY și setează `snipe_ms = 2 × RTT + 250 + marjă`.
3. Preț: profit-max în zone fără alți vânzători; în zone disputate undercut mic (diferențele de rating
   rămân mici în 50 ticks: ±0.3); E1 obligatoriu.
4. Aprovizionare: evită furnizorul pe care tocmai l-ai văzut plin; anulează QUEUED după 1 tick
   (o livrare pierdută din 4 = 25% > 20% penalizare); păstrează 25% din capacitatea vizibilă ca marjă
   pentru cozile invizibile ale rivalilor.
5. Rulează tracker-ul din tick 1; integrează estimatorul comun (extensie §4) dacă rămâne timp.

---

## 8. README — cum rulezi harness-ul

```sh
cd "/Users/vic/Documents/hackathon sap/sap-hackathon/research/strategy/scripts"
source "/Users/vic/Documents/hackathon sap/sap-hackathon/bot/training/.venv/bin/activate"
# (opțional) export SIM_REF=/cale/spre/sim-ref   # default: ../../sim-ref al workspace-ului

# un joc verbose
python -m tournament.run_tournament --one adaptive_snipe,value,llm,naive_default,overbid,sniper,monopoly,bigzone --seed 3
# un field arbitrar, 100 jocuri
python -m tournament.run_tournament --field adaptive_snipe,llm,llm,naive_default,overbid,bigzone,value,sniper --games 100
# suitele complete (field-uri, probe-uri, free-for-all) pe 8/16/24 echipe
python -m tournament.run_tournament --suite all --games 40 --sizes 8,16,24 --jobs 9 --json out.json
# doar anumite probe-uri
python -m tournament.run_tournament --suite probe --probes adaptive_snipe,value --sizes 8,16 --games 80
# licitație ZONE_PARALLEL
python -m tournament.run_tournament --suite ffa --games 50 --zone-parallel
# acuratețea tracker-ului
python -m tournament.validate_tracker --games 30
```
Un joc cu 8 echipe durează ~0.1 s; 5.000 de jocuri (inclusiv 24 echipe) ~2 min pe 9 procese.

**Fișiere**
- `harness.py` — `Game` (licitație pe ceas virtual + PLAYING), `Ctx` (fațada cu informație publică),
  `Strategy` (clasa de bază), `TeamResult`.
- `common.py` — model de cerere din date publice, `Valuer` (valoare marginală), `Bidder`
  (incremental / late / snipe / jump, time-aware), `Operator` (aprovizionare + preț, stock-aware).
- `strategies.py` — toate strategiile + `REGISTRY`.
- `tracker.py` — `RivalTracker`; `validate_tracker.py` — validare față de adevărul din simulator.
- `run_tournament.py` — CLI, field-uri (`MIXES`), probe-uri, agregare.

**Cum adaugi o strategie (phase 2)**
```python
# strategies.py
class MyBot(SmartBase):                      # sau Strategy pentru control total
    name = "mybot"
    def __init__(self):
        super().__init__(bidder_mode="snipe", snipe_ms=450,
                         operator=Operator(price_competitive(0, 3), premium=1, stock_aware=True))
    def compute_cap(self, ctx, r, snap):     # suma maximă pentru runda r (sau None)
        return 20000 if ctx.map.stores[r.store_id].shelf_capacity >= 400 else None
REGISTRY["mybot"] = lambda: MyBot()
```
Hook-uri disponibile în `Strategy`: `setup`, `auction_step(ctx, snap) -> (round_id, amount) | None`,
`on_bid_result`, `on_playing_start` (tick 0, contractele sunt permise), `on_tick` (o dată pe tick).
Folosește doar API-ul `Ctx` (`leaderboard()`, `rating()`, `owner()`, `suppliers()`, `my_*`,
`set_price`, `sign_contract`, `cancel_contract`) — nu accesa `ctx._g`. Apoi
`--probes mybot` sau adaug-o în `MIXES`/`FFA` din `run_tournament.py`.

---

## 9. Limitări
- Toți boții „smart" folosesc același Operator de aprovizionare/preț; diferențele de PLAYING
  (pricing wars, hoarding de furnizori) sunt sub-explorate aici (domeniul altor agenți).
- Latența/jitter-ul e un model; calibrează `snipe_ms` pe serverul real.
- Arhetipurile de rivali sunt ipoteze; cel mai important parametru necunoscut e numărul de echipe
  serioase (surplus vs raritate) — botul trebuie să-l detecteze online (§3.2), nu să-l presupună.
- Valorile absolute de NW depind de Operator; clasamentele relative sunt mai robuste decât nivelurile.
