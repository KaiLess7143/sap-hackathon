# 03 — Contracte de aprovizionare, cash-flow și scoring (net worth)

Domeniu: supplier contracts, cash flow, formula de net worth. Toate cifrele de mai jos sunt
produse de scripturile din `research/strategy/scripts/supply/` (rulare: vezi §12), pe simulatorul
validat `sim-ref/` și pe un port literal al `ContractRefundCalculator.java`. Setări implicite:
50 ticks, 100.000 cash, d_max = 5, penalty 20%, harta Default.

---

## 0. TL;DR — top descoperiri

| # | Strategie / exploit | Impact (50 ticks, 2 magazine) | Etichetă | Încredere |
|---|---|---|---|---|
| F1 | **Over-count la refund → ciclul „sign → 3 livrări → cancel la endTick−1”.** Formula numără un tick rămas în plus față de livrările reale. Overhead per contract scade de la 1 tick de supply (hold) la 0,4 (=2·p). Cost/unitate la Sandfire: **20,40 vs 22,50** (−9,3%). | **+26…+35k NW** pe joc (izolat în sim, ~2,1–2,8/unitate); în lume unde toți sunt smart, cine nu-l folosește pierde ~37k | **SAFE** (formula + exemplul numeric sunt în manual) | Foarte mare (cod + sim + exemplu din manual) |
| F2 | **Câștigă coada de activare: `offeredPrice = listă + 1` pe furnizorii contestați + contracte „split” care umplu capacitatea rămasă + submit imediat după evenimentul `tick`** (tie-break = id contract). | +25…+72k NW față de un bot care oferă prețul de listă și pierde coada | **SAFE** | Mare pe mecanism, medie pe mărime (depinde de rivali) |
| F3 | **Dimensionare q = cererea „willing” prognozată exact** (formula e calculabilă din date publice), nu shelf-ul. q=shelf (400) → −119k; q×0,9 → pierde vânzări; q×1,05 ≈ neutru. | evită −100k+ | **SAFE** | Mare |
| F4 | **Working capital:** ajunge o singură rundă de prepay (q·preț·d). Pentru 2 magazine (~250/tick, d=5): **≈28,5k la 18/u, ≈35k la ladder mixt**. Sub 15k profitul scade abrupt. | limita de buget pentru licitație | **SAFE** | Mare |
| F5 | **End-game:** nu semna nimic la c ≥ N−1 (pierdere pură 20%); contractele live la final valorează exact cât un cancel (0,8·(r+1)); nu există niciun mod de a „crea” scor din contracte în ultimele tick-uri; aliniază ultimul ciclu să se termine la N (tail cu d = k+2). | ~1–2k | **SAFE** | Foarte mare |

Respinse (detalii §10): hogging pe Sandfire (te costă de 10× mai mult decât îi costă pe rivali),
exploit de floor rounding (≤0,8 puncte/contract), cancel QUEUED ca „bid ieftin”, overflow de
întregi, scor pozitiv din contracte semnate la final.

---

## 1. Mecanica exactă (timeline verificat)

Surse: `ContractService.java:123-124` (`endTick = currentTick + durationTicks`, `submittedTick = currentTick`),
`SimulationEngine.java:130-141` (ordinea în tick), `:273-295` (livrare plafonată la shelf),
`:299-329` (coada), `:331-345` (expirare ACTIVE), `ContractRefundCalculator.java:9-25`.

Contract semnat între tick-ul `c` și `c+1` (adică `currentTick = c`), durată `d`:

| moment | ce se întâmplă |
|---|---|
| submit (c) | plătești `q·price·d`; `endTick = c+d`; QUEUED |
| tick c+1, pas 2 | **nu livrează** (lista ACTIVE e citită la începutul tick-ului, `SimulationEngine.java:138`) |
| tick c+1, pas 3 | activare (dacă încape), `startTick = c+1` |
| tick c+2 … c+d | livrare la fiecare tick (pas 2), înainte de shopping → se vinde în același tick |
| tick c+d, pas 4 | expiră după ce a livrat (`tick >= endTick`) |

⇒ **un contract plătește d tick-uri și livrează maxim d−1** (confirmat în `s1_refund_timing.py`,
S1.a: „deliveries actually received if held: 4 of 5 prepaid (ticks 12..15)”). Exact ca exemplul
din manual (linia 205). `d = 1` nu livrează niciodată.

Refund ACTIVE (`ContractRefundCalculator.java:15-18`): `remaining = d − (currentTick − startTick)`.
După tick-ul `S+k` (k livrări primite) `remaining = d−k`, dar livrări reale rămase = `d−k−1`.
**Formula supra-numără cu exact 1 tick** (S1.a, coloanele „remTicks(formula)” vs „deliveries left”):

```
after tick  status  cum.deliv  value  remTicks(formula)  deliveries left
    11      ACTIVE      0       720          5                 4
    12      ACTIVE      1       576          4                 3
    13      ACTIVE      2       432          3                 2
    14      ACTIVE      3       288          2                 1      <- cancel aici
    15     EXPIRED      4         0          0                 0
```
(q=10, preț 18, d=5; valorile din simulator = portul Java la unitate.)

Penalty: `penalty = (rc/100)·p + (rc%100)·p/100` (long, trunchiat) = exact `floor(rc·p/100)`;
refund = `clamp(rc − penalty, 0, originalCost)` (`ContractRefundCalculator.java:21-24`).

Scor (`ScoringService.java:55-76`): `balance + Σ inventory × min(listPrice) + Σ refund(QUEUED/ACTIVE, currentTick)`;
prețul minim e calculat pe toți furnizorii produsului (`:156-163`) = 18. Leaderboard-ul final
e înghețat în `finishGame` în același tick N, după shopping (`SimulationEngine.java:147-149`,
`GameStateService.java:140-150`).

Coada (`SimulationEngine.java:299-329`): întâi expiră QUEUED cu `tick >= endTick`, apoi per
furnizor sortare `offeredPrice` desc, **first-fit** (un contract mai mic și mai ieftin poate
intra dacă unul mai mare nu încape). Lista vine din `findScopedContracts ... order by c.id`
(`SupplierContractRepository.java:14-16`, `GameScopeService.java:121-126`) și `sorted()` e stabil
⇒ **la `offeredPrice` egal câștigă contractul cu id mai mic = trimis primul**.

---

## 2. F1 — Exploit-ul over-count: ciclul „cancel la endTick−1” — **SAFE**

**Mecanism.** Manual „Supplier Contracts → CANCELLED” (liniile 195-207) + `ContractRefundCalculator.java:16-17`.
Dacă anulezi după k livrări, cost net = `d − (1−p)(d−k)` = `k + p·(d−k)`. Cel mai mare k permis
pentru un ACTIVE încă anulabil este `k = d−2` (la `endTick−1`; la `endTick` e deja EXPIRED).
Overhead per contract (în „tick-uri de supply plătite fără livrare”):

* hold până la expirare: **1** (d plătite, d−1 livrate)
* cancel la endTick−1: **2·p = 0,4** la p=20% (formula „vede” 2 tick-uri rămase, livrezi 1 mai puțin)

Cost per unitate livrată (× prețul oferit) — `s1_refund_timing.py` S1.b/S1.c:

| k livrări înainte de cancel (d=5) | 1 | 2 | **3** | hold (4) |
|---|---|---|---|---|
| cost/unit (×preț) | 1,80 | 1,30 | **1,133** | 1,25 |
| la Sandfire 18 | 32,40 | 23,40 | **20,40** | 22,50 |

Parametric (S1.c, best cancel vs hold, cost × prețul de listă):

| playingTicks | d_max | hold | cancel p=0 | p=10 | **p=20** | p=30 | p=50 | economie @18 |
|---|---|---|---|---|---|---|---|---|
| 16–19 | 1 | ∞ | ∞ | ∞ | ∞ | ∞ | ∞ | — (nicio livrare posibilă!) |
| 20–29 | 2 | 2,000 | — | — | — | — | — | 0 (cancel imposibil) |
| 30 | 3 | 1,500 | 1,000 | 1,200 | **1,400** | 1,600 | 2,000 | 1,80 |
| 50 | 5 | 1,250 | 1,000 | 1,067 | **1,133** | 1,200 | 1,333 | 2,10 |
| 100 | 10 | 1,111 | 1,000 | 1,025 | **1,050** | 1,075 | 1,125 | 1,10 |
| 200 | 20 | 1,053 | 1,000 | 1,011 | **1,022** | 1,033 | 1,056 | 0,55 |
| 500 | 50 | 1,020 | 1,000 | 1,004 | **1,008** | 1,013 | 1,021 | 0,22 |

Regulă: cancel-ul bate hold-ul dacă `2p < 1` (p < 50%) și `d ≥ 3`. Verificat în engine (S1.d):
d=3: 27,00→25,20 (−6,7%); d=5: 22,50→20,40 (−9,3%); d=10: 20,00→18,90 (−5,5%); d=20: 18,95→18,40 (−2,9%).

**Impact pe joc** (`s4_policy_sim.py`, 3 seeds × 8 rotații de magazine, comparație pereche):
* rivali baseline HOLD: `CANCEL+split+premium1` = +72,1k vs `HOLD+split+premium1` = +37,6k ⇒
  **over-count izolat ≈ +34,6k NW** (~12,5k unități vândute ⇒ ~2,8/unitate, ladder mixt).
* toată lumea `CANCEL+split+premium1`: cine trece pe HOLD pierde **−37,6k**.
* parametric (`--param`, 2 seeds): T=30: +69,5k vs +42,7k; T=100: +75,5k vs +49,2k;
  T=200: +144,4k vs +115,5k ⇒ ~+27…+29k din over-count indiferent de lungime (mai multe unități
  compensează economia relativă mai mică).

**Când se aplică:** orice joc cu `d_max ≥ 3` (playingTicks ≥ 30 la fraction 0,1) și penalty < 50%.
**Ritm:** un contract nou per magazin la fiecare `d−2` = 3 tick-uri (vs 4 la hold). ~17 contracte
per magazin per joc de 50 → ~35–110 contracte total (cu split): limitele 256 live / 5.000 total nu
contează.

**Riscuri / counter-play:**
* La fiecare reînnoire reintri în coadă (la 3 tick-uri în loc de 4) → mai multă expunere la
  contention. Fără premium, `CANCEL` simplu a dat doar +12k (vs +60k cu premium) — F1 trebuie
  combinat cu F2.
* Renewal-ul trebuie activat la tick-ul `endTick−1` al contractului vechi, când cel vechi încă
  ocupă capacitate (are nevoie de 2q la furnizor într-un pas de activare). Split-ul în 2–3
  sub-contracte decalate (`streams`) reduce vârful la q·(1+1/n).
* Organizatorii ar putea „repara” formula. Garda: după primul cancel, compară delta de balance cu
  `0.8·q·price·(d−k)`; dacă diferă, treci automat pe HOLD.
* De ce SAFE: formula exactă **și** un exemplu numeric care arată over-count-ul sunt în manual
  (linia 207: „cancelled after tick 13 … 5 − (13 − 11) = 3 remaining ticks” deși mai rămân doar
  livrările 14 și 15). Folosim regula publicată, nu un bug ascuns.

---

## 3. Durată și timing (ipoteza 2) — **SAFE**

* **Durata optimă = d_max** în ambele moduri (cost/unit = `1 + 2p/(d−2)` la cancel,
  `1 + 1/(d−1)` la hold, ambele descrescătoare în d). Excepție: jocuri lungi cu cash limitat —
  prepay-ul scalează cu d (S6: d=20, q=250 ⇒ 90k). Alege `d = min(d_max, floor(cash_disp / (q·preț)))`
  și crește d pe măsură ce intră revenue; d=10 dă deja 1,05×.
* **Momentul submit-ului în intervalul dintre tick-uri nu schimbă livrările** (endTick depinde doar
  de `currentTick`), dar **contează pentru tie-break**: la `offeredPrice` egal câștigă id-ul mai mic.
  Submit imediat după evenimentul `tick` SSE.
* **Chaining:** pentru shelf continuu, contractul nou se semnează la `c = (ultimul tick acoperit) − 2`
  (livrează din c+2). În S4 regula „gap filler” (asigură q la tick-ul c+2) dă 0 overflow și
  fulfillment ~100%.
* **Tick 1 e mereu fără stoc** (contractele semnate la c=0 livrează prima dată la tick 2). Truc
  minor (domeniul pricing): preț ≥ prețul de rezervare (≈66) până după tick 1 ⇒ willing demand 0 ⇒
  fără stockout penalty (−0,04 rating la ceilalți). În S4: ~+3k, în zgomot. **SAFE**, încredere medie.
* **Cancel QUEUED** = 80% înapoi (S1.e: 720/900), după endTick = 0. Util doar ca fallback când
  furnizorul nu are capacitate vizibilă (vezi §4).

---

## 4. F2 — Coada de activare, premium, split (ipoteza 3) — **SAFE**

**Este supply-ul rar?** (`s3_supply_demand.py`) Global nu: cererea willing la prețul ≈33 e ~2.000/tick
(16 magazine deținute) vs 5.027 capacitate. **Dar furnizorii ieftini sunt contestați:** Sandfire (18) +
Mirage (19) = 1.214/tick = 61% din cerere; la 33 marginalul e Amber (23). Cererea per echipă ~250/tick ⇒
Sandfire singur acoperă ~2,4 echipe. Diferența 18 vs 23 = 5/unitate ≈ 60k pe joc — de aici miza.

**Costul unei activări ratate e mare:** fiecare tick în coadă pierde o livrare deja plătită (endTick fix),
iar cancel-ul QUEUED costă 20% din tot. În S4 baseline-ul pierde ~11 contracte/joc în coadă.

Rezultate S4 (rivali baseline HOLD la preț de listă; ΔNW vs același joc cu baseline):

| politica echipei mele | ΔNW | cost net / unitate livrată | mix furnizori (18/19/22/23) |
|---|---|---|---|
| HOLD la listă (baseline) | 0 | 28,48 | 20/31/31/18% |
| HOLD + split | +10,0k | 27,41 | 40/38/18/5% |
| HOLD + premium 1 | +25,8k | 27,09 | 28/21/29/23% |
| HOLD + split + premium 1 | +37,6k | 26,15 | 39/26/25/9% |
| CANCEL + split | +22,3k | 25,75 | 45/30/19/6% |
| **CANCEL + split + premium 1** | **+72,1k** (min +35,4k) | **23,43** | 46/27/18/8% |
| CANCEL + split + premium 1, 3 streams | +94,8k (min +45,2k) | 21,73 | 99/1/0/0% |
| CANCEL + split + premium 2 | +57,7k | 24,58 | idem |

Război de premium (toți ceilalți `CANCEL+split+premium1`): premium 2 → +69,7k; premium 4 → +40,5k.
Lumea „toți CANCEL+split” fără premium: premium 1 → +72,2k, premium 3 → +43,0k.
⇒ **cel mai bun premium = (premium-ul rivalilor) + 1**, nu mai mult; fiecare unitate de premium costă
~1/unitate × ~12,5k unități ≈ 12–14k. Plafon rațional: nu plăti la Sandfire mai mult decât prețul de
listă al următorului furnizor cu capacitate vizibilă liberă.

**Split (first-fit):** contractul trebuie să încapă întreg (`SimulationEngine.java:318`); împărțirea
cererii în bucăți care umplu exact capacitatea rămasă vizibilă (`capacity − usedCapacity` din
`GET /suppliers`) a mutat 20%→40% din volum pe Sandfire. **3 streams decalate** reduc vârful de
capacitate la reînnoire; contra rivalilor naivi au dus la 99% Sandfire.

**Hogging / supply denial — RESPINS** (`s5_supply_denial.py`): să ții toată capacitatea liberă de la
Sandfire cu contracte care se varsă (overflow) te costă 20,40–22,50 per unit-tick, iar rivalul mutat
pierde 1–5 per unit-tick, împărțit la 7 rivali.

| scenariu | ΔNW-ul meu | ΔNW cel mai bun rival | marja mea vs liderul |
|---|---|---|---|
| rivali baseline, hog 1 furnizor | −160,5k | −13,7k | −146,8k |
| rivali baseline, hog 2 furnizori | −165,9k | −5,9k | −160,0k |
| rivali smart, hog 1 | −71,1k | −0,06k | −71,1k |
| rivali smart, hog 2 | −76,8k | −0,25k | −76,6k |

Etichetă hogging: SAFE ca regulă, dar dezastruos economic. Notă: un contract ACTIVE trece printr-un pas
de livrare la fiecare tick în care blochează capacitatea, deci denial-ul nu poate fi niciodată gratuit
(nici la penalty 0).

---

## 5. F3 — Dimensionarea q per magazin (ipoteza 4) — **SAFE**

* Livrarea vine înaintea shopping-ului în același tick ⇒ **q = cererea willing prognozată** dă stoc ~0 la
  finalul tick-ului și fulfillment ~100%. Prognoza e exactă din date publice: `zone-stats` (rating-uri +
  owners), populații, prețul propriu: `Σ_zone round(round(round(pop·r/Σr)·1.5)·(1 − P/R))`,
  `R = 3·avg(listPrice) = 65,57`.
* Magazin multi-zonă: un singur shelf ⇒ q = suma pe zone.
* Shelf-ul nu e limita pentru un tick de vânzări la prețuri sănătoase (S3.c: willing@33 maxim 345 la
  Malachite (shelf 440) când vecinii nu sunt deținuți); contează doar ca buffer. Stocul nu are cost
  de păstrare ⇒ asimetrie: lipsa (marjă pierdută ~10–13/u + penalizare de rating) e mai scumpă decât
  surplusul (~2,4/u la final, valorat la 18).
* S4 (CANCEL+split, fără premium): q×1,0 → 9.731 vândute; q×1,05 → 10.082 vândute, 39 overflow
  (Δ ≈ +2k, în zgomot); q×0,9 → 8.803 vândute (−3k). **q=400 fix (naiv) → −119k** (2.782 unități
  aruncate, cash blocat, 82 semnări eșuate).
* Recomandare: `q = ceil(forecast × 1.03) + max(0, (buffer_țintă − stoc_proiectat)/3)`, cu buffer ≈ 10–20%
  din cererea pe un tick, și niciodată `stoc + q > shelf`.
* Rating-ul crește demand-ul încet (S3.d: Malachite 3,0→5,0 = 345→381/tick) ⇒ re-prognozează la fiecare
  reînnoire (o dată la 3 tick-uri).

---

## 6. F4 — Cash-flow / working capital (ipoteza 5) — **SAFE**

`s6_cashflow.py` (model determinist cu timing-ul exact): cash-ul minim după licitație pentru ca niciun
contract să nu fie sărit (vânzare la 33, Sandfire 18):

| q total (2 magazine) | hold d=5 | cancel d=5 | cancel d=3 | d=10 (T=100) | d=20 (T=200) |
|---|---|---|---|---|---|
| 150 | 13,5k | 17,1k | 16,2k | 27,0k | 54,0k |
| 250 | 22,5k | **28,5k** | 27,0k | 45,0k | 90,0k |
| 350 | 31,5k | 39,9k | 37,8k | 63,0k | 126,0k |

Ladder mixt (~22/u): ×1,22 ⇒ **~35k pentru 250/tick la d=5**. După tick 2, revenue-ul (q·33/tick)
depășește reînnoirile ⇒ cash-ul doar crește. Cancel-ul cere puțin mai mult (al doilea contract se
semnează la c=3, înainte să intre suficient revenue).

Validare în S4 (rivali 100k; profit = NW − cash de start, `CANCEL+split+premium1`):
5k → 61k; 10k → 100,6k; 15k → 116,6k; 20k → 122,2k; **30k → 124,9k**; 50k → 128,4k; 100k → 120,3k.
⇒ **Regula pentru licitație: păstrează ≥ ~30–35k (2 magazine, 50 ticks).** Sub 15k profitul scade
abrupt. În jocuri lungi alege d după cash (vezi §3). Fiecare 1k în plus peste ~35k nu mai produce
profit din supply; e cash disponibil pentru licitație.

---

## 7. F5 — Scoring și end-game (ipoteza 6) — **SAFE**

`s2_endgame_and_rounding.py`, un contract (q=10, 18, d=5) semnat după tick-ul c, N=50:

| c | status@N | unități | valoare@N | cost | ΔScor, marfă nevândută (18) | ΔScor, vândută la 33 |
|---|---|---|---|---|---|---|
| 45 | EXPIRED | 40 | 0 | 900 | −180 | +420 |
| **46** | ACTIVE | 30 | 288 | 900 | **−72** | +378 |
| 47 | ACTIVE | 20 | 432 | 900 | −108 | +192 |
| 48 | ACTIVE | 10 | 576 | 900 | −144 | +6 |
| 49 | ACTIVE | 0 | 720 | 900 | −180 | −180 |

* **Semnarea la final NU crește scorul** dacă marfa nu se vinde peste ~20,4: la submit scorul scade
  imediat cu 20% din cost (S2.b: −18 per unitate de q), fiecare livrare adaugă +3,6 (inventar 18 −
  0,8·18), expirarea costă −10,8. Max „valoare peste cost” e imposibil: refund ≤ 0,8·original.
* Contractele live la N sunt evaluate exact ca un cancel ⇒ **nu e nevoie să anulezi manual la final**
  (score-neutral); ultimul ciclu cu c=N−4 (k=3) e la fel de eficient ca ciclul normal.
* **Nu semna la c ≥ N−1** (S4 „HOLD no endgame stop”: −1,25k). La c=N−2 o singură livrare costă 1,8×
  cu d=5; **folosește d=3 pentru tail** (1,4×). În general un tail de k livrări: semnează la N−k−1 cu
  `d = k+2` ⇒ cost `1 + 0,4/k`.
* **Inventarul de la final** e evaluat la 18 indiferent de cât ai plătit (`ScoringService.java:156-163`):
  fiecare unitate rămasă pierde (cost efectiv − 18) ≈ 2,4–5. Minor (≤ 1 tick de q). Țintește stoc ~0
  la N; nu cumpăra niciodată „ca să ții inventar”: costul efectiv e mereu > 18 (cel mai mic: 18·(1+2p/(d−2))).
* QUEUED la final = 0,8·d·cpt (întreaga durată) dacă `endTick > N`, altfel 0 — tot o pierdere de 20%.

---

## 8. Rotunjirea (floor) penalty-ului (ipoteza 6c) — RESPINS ca exploit

* `refund = rc − floor(0,2·rc) = ceil(0,8·rc)`; câștig maxim **0,8 puncte per refund** (rc ≡ 4 mod 5).
  rc minim = 18·1·1 = 18 ⇒ penalty-ul **nu e niciodată 0** la p=20% (ar trebui rc ≤ 4).
* Plafon teoretic: 5.000 contracte × 0,8 = 4.000 puncte; realist (~30–110 cancel-uri) ≈ 25–90 de puncte.
  Plus valoarea live la final: ≤ 256 × 0,8 ≈ 205. Neglijabil.
* Doar dacă organizatorii pun **p ≤ 5%** devine posibil penalty 0 (p=1%: rc < 100; p=2%: rc < 50;
  p=5%: rc < 20), dar contractele ar avea 1–5 unități/tick ⇒ supply irelevant cu limita de 256 live.

---

## 9. Discrepanțe manual ↔ cod (ipoteza 7)

1. **Over-count**: nu e discrepanță, e consistent în manual (formulă + exemplu) și în cod. E doar
   neintuitiv („refund equals the contract's current score value” e adevărat, dar „remaining ticks”
   ≠ livrări rămase).
2. `ContractService.java:81` — comentariul spune „default 1.0 = whole game”, dar `GameProperties.java:83`
   are `maxContractDurationFraction = 0.1`. Codul efectiv = 0,1 (ca în manual). Comentariu învechit,
   fără efect.
3. **playingTicks < 20 ⇒ d_max = 1 ⇒ nicio livrare posibilă** (`ContractService.java:84-85` + coada).
   Consecință: dacă organizatorii aleg un joc foarte scurt, scorul = cash − licitație; contractele pot
   doar pierde. Strategie: câștigă un magazin cu bid minim (evită DNQ), nu semna nimic.
   20–29 ticks ⇒ d=2 ⇒ 1 livrare la 2 plătite (36/u la Sandfire) — profitabil doar la prețuri ~45+.
4. Tie-break-ul cozii (id crescător) nu e documentat în manual; rezultă din `order by c.id` +
   sortare stabilă.
5. Overflow aritmetic: cost max contract `1e6 × 793 × 10.000 = 7,9e12` < `Long.MAX` ⇒ nu e
   atingibil; `multiplyExact` ar da 400, nu wrap-around. Scorul folosește `addExact` ⇒ tot fără
   exploit.
6. Concurență: `@GameMutation` serializează tick-ul și request-urile (`GameMutationConfiguration.java`),
   iar `cancelIfCancellable` e update condiționat ⇒ nu există cursă cancel/expire sau dublu refund.

---

## 10. Ipoteze respinse

| Ipoteză | Verdict | Dovadă |
|---|---|---|
| Hogging pe furnizorul ieftin ca să-i înfometezi pe rivali | Respinsă: −71…−166k pentru tine, ≤ −14k pentru liderul rival | S5 |
| Contracte semnate în ultimele tick-uri cresc scorul (valoare > cost) | Respinsă: ΔScor < 0 dacă marfa nu se vinde; c ≥ N−1 = −20% pur | S2.a/b |
| Floor rounding cu contracte mici ⇒ refund 100% | Respinsă la p=20% (rc ≥ 18 > 4); ≤ 0,8 pt/contract | S2.c |
| Cancel QUEUED ca „bid” ieftin pentru capacitate | Respinsă: QUEUED nu rezervă capacitate; cancel = −20% | cod `:309-326`, S1.e |
| Cumpără de la Sandfire ca să ții inventar (evaluat la 18) | Respinsă: cost efectiv ≥ 18·(1+2p/(d−2)) > 18 | S1.c |
| q = shelf capacity „ca să nu rămâi fără stoc” | Respinsă: −119k (overflow + blocare de cash) | S4 |
| Submit „chiar înainte de tick” dă mai multe livrări | Respinsă: endTick depinde doar de currentTick; submit-ul devreme câștigă doar tie-break-ul | cod `ContractService.java:123` |
| Premium mare „ca să fii sigur” | Respinsă: optim = premium-ul rivalilor + 1; +3/+4 pierd 30k | S4 |

---

## 11. Politica de contracte recomandată (pseudo-cod)

```text
const p   = cancelPenaltyPercent/100          # 0.2 implicit
const d   = maxDuration = max(1, min(T, floor(T*fraction)))
mode      = (d >= 3 and 2*p < 1) ? CANCEL : HOLD
if d == 1: never sign contracts (no delivery possible); win 1 store cheaply, keep cash.

on each `tick` event (currentTick = c), ASAP:
  # 0) safety check of the over-count exploit (once)
  after the first CANCEL: expected = floor-adjusted 0.8*q*price*(d-k); if balance delta != expected → mode = HOLD

  # 1) cancel cycle
  if mode == CANCEL:
     for ACTIVE contract with endTick-1 == c: DELETE /contracts/{id}      # after k=d-2 deliveries

  # 2) failed activations
  for QUEUED contract submitted before c:
     free = supplier.capacity - supplier.usedCapacity                    # GET /suppliers
     if free < q: DELETE it (80% back); premium[supplier] += 1 (capped, see 4)
     else keep (will likely activate next tick)

  # 3) gap filler per store, for tick t = c+2 (earliest delivery of a new contract)
  if t > N: stop signing                                                 # never sign at c >= N-1
  need = ceil(forecastWilling(store, price, public ratings) * 1.03) + bufferCorrection
         - Σ q of live contracts that will deliver at t   (lastDelivery = endTick-1 in CANCEL, endTick in HOLD)
  if need > 3% of forecast:
     dur = d
     if c+dur exceeds the game: use tail duration dur = (N - c - 1) + 2 (cost 1+0.4/k)
     dur = min(dur, floor(cashAvailable / (need*price)))                  # long games: capital limit
     # split over the supplier ladder, cheapest first, using VISIBLE free capacity
     for s in suppliers sorted by listPrice:
        take = min(need, s.capacity - s.usedCapacity - mySubmissionsThisTick[s])
        if take > 0:
           offered = s.listPrice + (s is contested ? premium[s] : 0)       # premium starts at 1
           POST /contracts {s, store, take, offered, dur}
           need -= take
     at game start: split the first contracts of each store into 2–3 staggered streams
     (durations d, d-1, d-2) so renewals don't all re-enter the queue on the same tick

  # 4) premium cap: never let listPrice+premium exceed the listPrice of the next supplier
  #    that still shows free capacity ≥ q (that one is a sure fill).

auction budget: keep ≥ q_total*avgPrice*d + ~25% (≈ 30–35k for 2 stores, 50 ticks)
end of game: nothing to do — live contracts are scored at cancel value; aim for ~0 stock at tick N.
```

---

## 12. Scripturi (reproductibilitate)

```bash
source "/Users/vic/Documents/hackathon sap/sap-hackathon/bot/training/.venv/bin/activate"
cd "/Users/vic/Documents/hackathon sap/sap-hackathon/research/strategy/scripts/supply"
export PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref"
python s1_refund_timing.py          # timeline, over-count, cost/unit table parametric, QUEUED cancel
python s2_endgame_and_rounding.py   # final-tick valuation, score dynamics, floor rounding, overflow
python s3_supply_demand.py          # supplier ladder vs demand, per-store demand vs shelf
python s4_policy_sim.py             # full-game policy comparison (~1 min); --param for 20/30/100/200 ticks
python s5_supply_denial.py          # hogging cost vs damage
python s6_cashflow.py               # minimum cash after auction
```

| Script | Secțiuni care îl folosesc |
|---|---|
| `common.py` | port Java `ContractRefundCalculator`, setup engine fără licitație |
| `s1_refund_timing.py` | §1, §2, §3 |
| `s2_endgame_and_rounding.py` | §7, §8, §9.5 |
| `s3_supply_demand.py` | §4 (raritate), §5 |
| `s4_policy_sim.py` | §2 (impact), §4 (tabel), §5, §6 (validare) |
| `s5_supply_denial.py` | §4 (hogging), §10 |
| `s6_cashflow.py` | §6 |

**Limitări:** S4/S5 folosesc prețul fix 33 pentru toți și un model simplu de rivali (HOLD la listă sau
aceeași politică); mărimea efectelor de contention (F2) depinde de cum se comportă rivalii reali.
Cifrele analitice (F1: 20,40 vs 22,50/unitate; overhead 0,4 vs 1; S6) nu depind de rivali.
**De verificat empiric pe serverul local** (agentul care deține portul 8080): (1) delta de balance la
cancel după tick-ul endTick−1 = `0.8·2·q·price`; (2) tie-break la offeredPrice egal = ordinea
submit-ului; (3) d=1 nu livrează niciodată.
