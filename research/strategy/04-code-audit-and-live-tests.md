# 04 — Audit de cod Java + teste empirice pe serverul real

Domeniu: audit linie cu linie al `game-server` (SpiceRush) față de manual, căutare de quirk-uri
exploatabile („fentări”), scurgeri de informații despre rivali și **verificare empirică** pe serverul
local (`http://localhost:8080`, profil `local`). Toate căile Java sunt relative la
`SpiceRush/game-server/src/main/java/com/hackathon/retail/`.

Scripturi și loguri brute: `research/strategy/scripts/live/` (`srlib.py` client stdlib, `game_a.py` …
`game_de.py`, `analyze_a.py`, `reconstruct.py`, `logs/*.jsonl`). Serverul a fost lăsat în **LOBBY**
(`POST /admin/reset`).

Etichete: **SAFE** = comportament documentat / folosire normală; **GREY** = exploatează un quirk,
plauzibil contestabil; **DSQ-RISK** = abuz de bug / regulă / identitate — NU folosim.

---

## 0. TL;DR — top descoperiri

| # | Descoperire | Impact | Etichetă | Încredere |
|---|---|---|---|---|
| T1 | **Refund-ul ignoră timpul de coadă și numără un tick „fantomă”**: pentru ACTIVE `remaining = D − (currentTick − startTick)`, dar livrările reale rămase sunt `D − 1 − q − elapsed` (q = tick-uri în coadă). Măsurat: refund 106 pentru 1 livrare rămasă de cost 66; refund **384 pentru 1 livrare rămasă de cost 120** (contract stat 2 tick-uri în coadă). | Ciclul „sign → cancel la `endTick−1`” scade costul/unitate cu ~9% (D=5) și recuperează 80% din contractele blocate în coadă | SAFE (formula e în manual) | Foarte mare (cod + live) |
| T2 | **Nu există eveniment pentru începutul PLAYING**; primul tick vine la o fază aleatoare (măsurat 514 ms după PLAYING la interval 1000 ms). Contractele trimise imediat după ultimul `auction CLOSED` (tick 0) livrează din tick 2; cele trimise la primul `tick` livrează abia din tick 3. | +1 tick de vânzări, −1 tick de stockout | SAFE | Foarte mare |
| T3 | **Preț ≥ prețul de rezervare (66 pe harta Default) ⇒ zero penalizare de stockout**; preț sub rezervare fără stoc ⇒ −0,04/tick (măsurat exact). Tick 1 e mereu fără stoc ⇒ setează 66 în AUCTION, coboară după tick 1. | +0,04 rating la start (≈1,3% clienți în plus pe zonă) | SAFE | Foarte mare |
| T4 | **Prețul NU mută clienții în tick-ul curent**: clienții se împart doar după rating; prețul acționează asupra rivalilor numai prin termenul de rating. Dar termenul de preț e uriaș: un rival care vinde la 0 (fără preț setat) ne-a scăzut ratingul cu **−0,084…−0,088/tick** (vs. maxim +0,004 din fulfillment). | Dumping-ul unui rival într-o zonă comună e cea mai rapidă armă de rating | SAFE (mecanică documentată) | Foarte mare |
| T5 | **Prețul rivalilor se reconstruiește exact din date publice** (Δ`totalRevenue` din leaderboard + rating-uri din `zone-stats` + populații + lista furnizorilor). Validat: prețul real în setul de candidați **69/69** cazuri; unic în 20/21 tick-uri pentru rival cu 1 magazin (după intersecție pe 3 tick-uri). Cheltuiala pe contracte = ΔtotalRevenue − Δbalance (exactă). | Pricing reactiv la rivali fără `publicStoreVisibility` | SAFE (doar API public) | Mare |
| T6 | **Licitație: deadline strict, fără fereastră după `endsAtEpochMs`**; închiderea vine la primul poll ≥ deadline (+2…+260 ms) dar toate bid-urile după deadline → 409 `ROUND_EXPIRED`/`NO_OPEN_ROUND`. SSE-ul de licitație e **cuantizat la 250 ms** ⇒ un bid aterizat în ultimele ~250 ms nu e văzut de rivali până la CLOSED. | Snipe la `endsAt − (latență + ~5 ms)` | SAFE | Foarte mare |
| T7 | **ZONE_PARALLEL: ordinea batch-urilor e deterministă (ordinea id-urilor de zonă)**; FALLBACK confirmat live pentru lipsă de cash și pentru plafon de magazine. SEQUENTIAL: ordinea e aleatoare (HashSet pe identitate), FALLBACK imposibil. | Planificare buget + tactică de „descurajare” (GREY) | SAFE / GREY | Foarte mare |

Respinse / nefolositoare: overflow de întregi (peste tot `multiplyExact`), bypass auth admin cu
sufix `;.js` (403), floor-rounding la penalizare (≤1 unitate), bid acceptat după deadline (nu există),
cooldown per IP (e per echipă), valoare de scor > cost pentru contracte semnate la final (0,8×).

---

## 1. Metodologie

Jocuri custom create cu `POST /admin/game/init` + `publish` + `start-auction`, conduse din Python
(un thread SSE spectator + SSE per echipă + polling REST), sold mare (1.000.000) ca să elimin
constrângerile de cash unde nu erau testate.

| Joc | Config | Ce a testat |
|---|---|---|
| A (`game_a.py`) | SEQUENTIAL, runde 2 s, tick 1000 ms, 25 ticks, fraction 0,2 (D max 5), 8 echipe | cooldown, payload invalid, deadline probes, refund-uri (H1/H2), coadă, stockout/monopol (H4/H5), scor final (H3), scurgeri info |
| B (`game_b.py`) | ZONE_PARALLEL, runde 3 s, sold 1000, max 2 magazine | FALLBACK (cash + plafon), probe sub-milisecundă la deadline |
| C (`game_c.py`) | 2 echipe în aceeași zonă (7) | dumping la preț 0, oracle DELETE pe contract străin |
| D/E (`game_de.py`) | 15 ticks fraction 0,1; 10 ticks fraction 0,5 | jocuri scurte (D max 1), FIFO în coadă la preț egal |

Alocare în Jocul A: Alpha = magazinele 7 (monopol în zona 5, preț 60) și 10 (preț 66 ⇒ nu vinde
nimic ⇒ inventarul = livrările exacte); Beta = 1 (preț 40); Epsilon = 5 (preț 30) + 23 (66, fără stoc);
Gamma = 4 (preț 30, fără contracte); Delta = 13 (preț 66, fără stoc; contracte doar la final);
Zeta/Eta/Theta = magazine irelevante din probe-urile de licitație. R = 3 × 153/7 = **65,571**.

---

## 2. Ipoteze verificate empiric

| # | Ipoteză | Rezultat | Dovadă (log) |
|---|---|---|---|
| H1a | Refund ACTIVE numără `D − (currentTick − startTick)` deși prima livrare e la `startTick+1` (over-count) | **PASS** | C_B (3×22, D5, start 1, end 5) anulat la tick 4 după a 3-a livrare: refund **106** = 132 − floor(26,4). Livrări rămase reale: 1 (cost 66). `game_a.jsonl` `cancel` C_B |
| H1b | Over-count crește cu timpul de coadă | **PASS** (nou) | Q_wait1 (5×24, D5) trimis la tick 3, activat la tick 6 (`startTick 6`, `endTick 8`), anulat la tick 7 după 1 livrare: refund **384** = 0,8×4×120 pentru 1 livrare rămasă (120) |
| H1c | Un contract D trimis între tick-uri (fără coadă) dă D−1 livrări | **PASS** | C_A (7/tick, D5): inventar magazin 10 +7 la tick-urile 2,3,4,5 (4 livrări); ultima la `endTick`=5 |
| H2 | Penalizarea poate fi 0 (floor) pentru contracte mici ⇒ refund integral | **FAIL** | C_E (1×18, D2) anulat ACTIVE la tick 1: remainingCost 36, penalty 7, refund **29**. Cu prețuri de listă ≥ 18, `remainingCost ≥ 18` ⇒ penalty ≥ 3. Penalty 0 doar dacă remainingCost ≤ 4 (imposibil). Floor-ul câștigă < 1 unitate/contract |
| H3 | Contract semnat în ultimul tick contează la valoarea de cancel în leaderboard-ul final; valoare vs cost | **PASS (contează) / valoare < cost** | Delta: X (10×18, D5) la tick 22 + Y (1×18, D5) la tick 24. Final: score − balance = **864** = 20×18 (inventar) + 0,8×3×180 (X) + 0,8×5×18 (Y). Y valorează 72 pentru cost 90 (−20%). După FINISHED contractul → 409 `WRONG_PHASE` |
| H4 | Stockout înainte de prima livrare scade ratingul; preț ≥ rezervare îl evită | **PASS** | Gamma (4, preț 30, fără stoc): −0,04000 exact la fiecare tick (3,00 → 2,00 în 25 tick-uri). Delta (13) și Epsilon (23), preț 66, fără stoc: 3,00000 constant. Alpha (10), preț 66, CU stoc: 3,00000 constant |
| H5 | Monopol de zonă ⇒ termen de preț = 0 | **PASS** | Alpha (7), singurul magazin deținut în zona 5, preț 60 (aproape de R): tick 1 −0,04 (fără stoc), apoi **+0,004000/tick exact** (doar fulfillment 100%) |
| H6a | Ultimul bid acceptat vs `endsAtEpochMs` | **Deadline strict** | Acceptat: trimis la −4,9 ms (răspuns −1,5 ms). Respinse `ROUND_EXPIRED`: trimise la −1,96, −1,89, −0,88, +0,57…+15 ms. Procesarea server ≈ 3 ms ⇒ cutoff = momentul verificării `clock.instant() < endTime` sub lock (`AuctionService.java:173,197`). Nicio acceptare după deadline |
| H6b | Închiderea are loc mai târziu decât deadline-ul | **PASS (dar fără efect)** | `CLOSED` primit la +2,5…+16 ms sau +241…+263 ms (poll de 250 ms); bid-urile din acest interval → `ROUND_EXPIRED`; după închidere → `NO_OPEN_ROUND` |
| H6c | Un bid respins consumă cooldown-ul de 500 ms | **PASS** | amount 0 (400) → bid valid după 55 ms → **429** `retryAfterMs 445`; `"amount": 5.0` (400) → 429; `not json` (400) → 429; `"amount":"11"` în cooldown → 429. 429-ul NU resetează cooldown-ul (retryAfter scade 445→377) |
| H6d | Cooldown per echipă, nu per IP | **PASS** | Eta acceptat la 29 ms după 429-ul lui Theta, același IP |
| H6e | FALLBACK când high bidder-ul nu poate plăti / e plafonat | **PASS (ZONE_PARALLEL)**, imposibil în SEQUENTIAL | B: Theta 900 pe R25 + 800 pe R26 (sold 1000) → R25 HIGH_BIDDER, R26 **FALLBACK** la Zeta 50. Eta 300/200/100 pe 3 runde (max 2) → R31 **FALLBACK** la Delta 10. Sold final Theta 100, Zeta 950 |
| X1 | (agent 03) Cancel ACTIVE D5 după `endTick−1` (3 livrări) ⇒ refund = 0,8×2×qty×preț | **PASS** (cu floor pe penalizare: 106 vs 105,6) | ca H1a |
| X2 | (agent 03) Contracte QUEUED cu același `offeredPrice` pe același furnizor se activează FIFO | **PASS** | E1: Alpha (400, id 32) trimis înaintea Beta (400, id 33) pe furnizor 6 (cap 793) → Alpha ACTIVE tick 1, Beta QUEUED. E2 (inversat, după blocker): Beta (id 35) ACTIVE tick 3, Alpha (id 36) QUEUED. Cod: query `order by c.id` + sort stabil (`SupplierContractRepository.java:16`, `SimulationEngine.java:316`). Atenție: id-ul e global ⇒ FIFO între echipe |
| X3 | (agent 03) Contract D=1 nu livrează niciodată | **PASS** | C_D (A) și D_dur1 (D): inventar 0, contract în `expired` |
| X4 | (agent 03) Jocuri scurte ⇒ contractele pot să nu livreze | **PASS** | 15 ticks, fraction 0,1 ⇒ `D max = max(1, floor(1,5)) = 1`: D=2 → 400 „limit of 1 ticks”; D=1 → zero livrări în tot jocul. Regula: `N < 20` (la 0,1) ⇒ **nimeni nu poate primi marfă**; `20 ≤ N < 30` ⇒ D=2 ⇒ 1 livrare/contract (cost 2C/livrare, cancel-trick inutil) |

---

## 3. Constatări din audit (cod + live)

### 3.1 Ordinea tick-ului și sincronizare

**F1. Un singur lock global, echitabil (fair), serializează toate mutațiile.** `GameLifecycle.java:22`
(`new ReentrantLock(true)`), aplicat prin `@GameMutation` pe `tick`, `auctionTick`, `placeBid`,
`submitContract`, `cancelContract`, `setPrice`, `GET /teams/me`, `GET /stream`
(`GameMutationConfiguration.java:51`). ⇒ Nu există race-uri exploatabile între bid-uri, între bid și
închidere sau între contract și tick. Două bid-uri „în aceeași ms” se procesează serial; cel care ia
lock-ul primul devine high bid; al doilea, dacă e egal, primește `BID_TOO_LOW`. Tie-break la sume
egale = timestamp-ul acceptării. Impact: nicio fentare de concurență. **SAFE**, încredere mare.

**F2. Ordinea tick-ului corespunde manualului** (`SimulationEngine.java:125-154`): increment →
livrări din ACTIVE citite la începutul tick-ului → expirare/activare coadă → expirare ACTIVE →
shopping → rating → `finishGame` dacă `tick ≥ playingTicks` → broadcast. Ratingurile folosite la
împărțirea clienților sunt cele de la începutul tick-ului (actualizate abia în `updateRatings`,
`:539-544`) — confirmat de reconstrucția exactă a veniturilor (§4).

**F3. Primul tick vine la o fază aleatoare după PLAYING; nu există eveniment de „start”.**
Scheduler-ul de tick pornește la `start-auction` cu rată fixă (`SimulationEngine.java:244-251`) și
face no-op cât timp faza ≠ PLAYING. Tranziția în PLAYING se face în același `auctionTick` care
închide ultima rundă (`:201-207`). Live: ultimul `CLOSED` → PLAYING detectat în 14 ms → primul
`tick` la **+514 ms** (interval 1000). Contractele trimise la +11…18 ms după PLAYING au `endTick = D`,
s-au activat la tick 1 și au livrat din tick 2. Impact: botul trebuie să numere `CLOSED`-urile
(= numărul de magazine din hartă) și, la ultimul, să trimită contractele imediat (retry pe 409
`WRONG_PHASE` câteva zeci de ms); a aștepta primul `tick` pierde un tick de livrări. **SAFE**, mare.

**F4. Tick-ul real e stabil**: medie 1000,06 ms, min 982, max 1025 (Jocul A). Fereastra de reacție
între tick-uri ≈ intervalul minus ~20 ms de procesare.

### 3.2 Contracte

**F5. Refund / valoare de scor cu tick „fantomă” + timp de coadă ignorat** (`ContractRefundCalculator.java:14-18`).
`remaining = D` cât timp e QUEUED, apoi `D − (currentTick − startTick)`. Livrări reale rămase:
`endTick − currentTick` (cu `endTick = submittedTick + D`, `ContractService.java:123`). Diferența =
`1 + q` tick-uri (q = tick-uri de coadă), refundată la 80%. Măsurat (§2 H1a/H1b).
Consecințe:
- **Ciclul cancel-before-last**: cu activare imediată, costul pe livrare devine `(D−1,6)/(D−2)·C`
  în loc de `D/(D−1)·C`: D=3: 1,40 vs 1,50; D=4: 1,20 vs 1,33; **D=5: 1,133 vs 1,25 (−9,3%)**;
  D=10: 1,05 vs 1,11. Costul marginal al ultimei livrări dacă ții contractul = 1,6C (refund pierdut)
  ⇒ merită doar dacă nu poți obține unitățile altfel (capacitate saturată). Lanțul cere un contract
  nou la fiecare D−2 tick-uri și capacitate dublă pentru 1 tick (noul contract se activează în
  tick-ul în care vechiul încă e ACTIVE). Analiză economică completă în `03-supply-and-scoring.md`.
- **Contractele blocate în coadă**: nu le lăsa să expire QUEUED (0 refund). Anulează-le la cel
  târziu `endTick−1` ⇒ 80% înapoi (măsurat 384/480). Dacă s-au activat târziu, cancel imediat după
  penultima livrare dă `0,8·(q+2)·C` (măsurat 384 pentru o livrare de 120).
**SAFE** (formula e publicată în manual), încredere foarte mare.

**F6. Livrări = D−1 fără coadă; D=1 nu livrează; jocuri scurte pot face aprovizionarea imposibilă**
(§2 H1c, X3, X4; `ContractService.java:80-89`). Verifică `playingTicks` și fracția la start: dacă
`floor(N·f) ≤ 1`, singura sursă de scor e cash-ul inițial — nu licita nimic scump.

**F7. Penalizare floor-uită în favoarea jucătorului** (`ContractRefundCalculator.java:21-23`): câștig
< 1 unitate/contract. Nefolositor. **SAFE**.

**F8. `POST /contracts` întoarce 200 cu body gol; id-ul contractului vine doar în evenimentul SSE
`contracts` de la următorul tick** (submit nu trimite eveniment: `ContractService.java:58-130`,
`ContractController`; cancel trimite: `:177`). Pentru a anula în același tick trebuie fie reconectat
SSE (snapshot; 12 reconectări/min), fie ghicit id-ul (id-urile sunt globale, secvențiale). Impact:
plănuiește cancel-urile cu un tick înainte. **SAFE**.

**F9. Coadă: prioritate `offeredPrice` desc, apoi id (FIFO global), „must fit entirely”, un contract
mai mic poate sări unul mare care nu încape** (`SimulationEngine.java:309-327`). Capacitatea eliberată
de expirare e disponibilă abia la tick-ul următor (activarea rulează înaintea expirării, `:140-141`);
cea eliberată de cancel e imediat disponibilă (`ContractService.java:167-171`). Live: X2. **SAFE**.

**F10. Overflow/aritmetică**: cost, refund, scor — toate cu `Math.multiplyExact/addExact`
(`ContractService.java:91-97`, `ScoringService.java:63-75`) ⇒ 400 la depășire, nu wrap. Prețul de
vânzare 1..1.000.000, revenue `long`. Fără exploit. **SAFE**.

### 3.3 Shopping și rating

**F11. Împărțirea clienților depinde DOAR de rating, nu de preț** (`SimulationEngine.java:383-407`).
Clienții alocați unui magazin prea scump pur și simplu nu cumpără — nu migrează la rival. ⇒ Prețul
optim pentru tick-ul curent e `argmax p·min(stoc, round(pool·(1−p/R)))`, independent de rivali;
rivalii contează doar prin dinamica ratingului (cota de clienți din tick-urile următoare).
**SAFE**, încredere foarte mare (reconstrucția exactă din §4 o confirmă).

**F12. Magazinele deținute dar goale/fără preț iau totuși clienți**; cele nedeținute nu
(`:384-386`, filtru `owner != null` + participant). Un rival cu magazin mort în zona ta îți „fură”
~1/n din populație pe care nimeni nu o servește. Corolar: fiecare magazin rămas nevândut la licitație
crește cota celorlalți din zonă. DSQ-ul NU scoate magazinele echipei din împărțire (doar blochează
acțiunile, `GameScopeService.java:91-104`).

**F13. Fără preț setat ⇒ preț 0** (`:427`), vinde gratis și intră în media zonei cu 0. Live (Jocul C):
Beta fără preț + stoc 150/tick în zona 7 lângă Alpha la 40 ⇒ Alpha **−0,0843, −0,0864, −0,0875,
−0,0909/tick**, Beta +0,044/tick; când stocul lui Beta s-a terminat, Alpha a revenit la +0,004/tick.
Același efect apare la orice rival care vinde mult sub medie (dumping). Termenul de preț
`(avg − p)/avg·0,05` nu e plafonat; poate depăși 0,05 în minus când avg e mic.
Impact: (a) apărare — într-o zonă cu un dumper, ratingul tău se prăbușește dacă rămâi scump;
(b) atac — vânzarea ieftină într-o zonă comună scade ratingul rivalului de ~20× mai repede decât
orice recompensă de fulfillment. **SAFE** (mecanică documentată), încredere foarte mare.

**F14. Monopol de zonă ⇒ zero termen de preț** (`:552`, `< 2` magazine distincte care au vândut).
Live H5. Contează „magazine distincte care au vândut efectiv”, nu proprietari distincți: dacă deții
2 magazine în aceeași zonă, ele se compară între ele. Pentru un magazin multi-zonă, unitățile vândute
în zona-monopol intră la numitor (`:530-533`) ⇒ **diluează** penalizarea de preț din zona competitivă.
**SAFE**.

**F15. Fulfillment** (`:508-517`) exact ca în manual; „willing demand = 0” ⇒ delta 0 (H4). La R=65,571,
prețul 66 dă fracție 0; prețul 65 dă `round(pool·0,0087)` = 0 pentru pool < 58. Rotunjiri Java
`Math.round` (half-up) independent pe zonă — sume pot depăși populația cu câteva unități; neglijabil.

### 3.4 Scoring (net worth)

**F16. Formula = manualul** (`ScoringService.java:55-80`): cash + inventar × **cel mai mic preț de
listă** (`:156-163`, 18 pe Default, indiferent cât ai plătit) + refund-ul curent al contractelor
QUEUED/ACTIVE (același calculator ⇒ include tick-ul fantomă). Leaderboard-ul final e înghețat după
shopping+rating-ul tick-ului N (`GameStateService.java:140-150`). Live H3: 864 exact. Inventarul
cumpărat la 24 și nevândut la final pierde 6/unitate; contractele semnate la `N−1` pierd 20%.
**SAFE**.

**F17. Scor intermediar poate „sări”**: `GET /leaderboard` nu ia lock-ul; `tickCounter` se incrementează
înainte de commit (`GameStateService.java:87`), deci un leaderboard citit în timpul procesării poate
evalua contractele cu tick+1 pe starea veche. Doar cosmetic (scorul final e calculat sub lock).

### 3.5 Licitație

**F18. Deadline strict** (H6a/H6b; `AuctionService.java:173,197,209-213`). Rundele SEQUENTIAL durează
efectiv `duration + ~250 ms` (următoarea rundă se deschide la poll-ul de închidere).

**F19. SSE de licitație cuantizat la 250 ms** (`SimulationEngine.java:209-231`: se trimite doar starea
schimbată, la fiecare poll). Live: bid-ul lui Theta (11) nu a fost niciodată difuzat (depășit de Eta
în aceeași fereastră); update-uri la −1499 și −997 ms față de deadline. ⇒ un bid care aterizează după
ultimul poll dinainte de deadline (~ultimele 250 ms) e invizibil pentru rivali până la `CLOSED`.
Rivalul nu are cum să răspundă. Tactica: snipe la `endsAt − (RTT/2 + ~10 ms marjă)`; pe serverul
de competiție măsoară RTT în LOBBY. **SAFE** (manualul spune explicit că deadline-urile nu se extind).
Prima rundă: evenimentul OPEN ajunge cu ~257 ms întârziere (toți egal).

**F20. Oracle de high bid**: un bid prea mic întoarce `"Bid must exceed current high bid of 12"`
(`AuctionService.java:185`, live). Dă high bid-ul curent între poll-uri, cu prețul unui slot de
cooldown (500 ms). Util rar (de ex. verificare cu ~600 ms înainte de snipe). **SAFE/GREY** (mesaj de
eroare documentat implicit), încredere mare.

**F21. Cooldown** (`AuctionBidFilter.java:57-73`, `AuctionBidLimiter.java:34-54`): per echipă, consumat
de orice cerere care trece de autentificare + fază + participant (inclusiv JSON invalid, sumă invalidă,
rundă greșită, ALREADY_LEADING, STORE_LIMIT); NU consumat de wrong-phase/non-participant/429.
Implicație: nu trimite niciodată bid-uri „de test”; validează local suma (întreg, > high, ≤ sold).

**F22. ZONE_PARALLEL** (`GameService.java:902-938`, `AuctionService.java:57-69,113-133`):
- Batch-urile sunt **deterministe**: zona 1, apoi zona 2 (magazinele încă nealocate), … (singleton-urile
  se unesc cu vecinul). Pe Default: {10,15,18,24}, {2,8,16}, {6,9,20,21}, {11,17,22}, {3,7,14},
  {5,12,19}, {1,4}, {13,23} (confirmat live, Jocul B). ⇒ poți planifica bugetul pe batch-uri.
- Închidere în ordinea high bid-ului descrescător; fiecare rundă încearcă bid-urile de sus în jos;
  FALLBACK live (H6e).
- **Tactica de descurajare (GREY)**: o echipă care va fi plafonată după runda cu cel mai mare bid din
  batch (ex. are deja 1 magazin) poate plasa bid-uri mari pe celelalte runde din batch (fiecare ≤ sold);
  rivalii văd un high bid uriaș și renunță, dar la închidere echipa e plafonată ⇒ FALLBACK la ofertele
  mici sau magazin **nevândut** (=> mai puțini concurenți în zona ta, F12). Manualul descrie mecanismul,
  dar intenția e „shill bidding” — contestabil. Contra-tactică (SAFE): pune mereu o ofertă mică de
  fallback pe rundele dorite chiar dacă high bid-ul afișat e mare.
- SEQUENTIAL: ordinea rundelor vine din `HashSet<Store>` fără `hashCode` (identitate,
  `GameService.java:890-895`) ⇒ imprevizibilă (confirmat: ordine diferită de id/hartă). FALLBACK
  imposibil (plafonul e verificat la bid, soldul nu scade între bid și închidere).

### 3.6 Limite, securitate, identitate

**F23. Rate limits** (`AuthenticatedRequestLimitFilter.java`, `application.yml:47-89`): 1000 req/s per
echipă (burst 2000), scrieri 100/s (burst 200), SSE reconnect 12/min, contracte 256 live / 5000 total.
Niciuna nu limitează o strategie normală (un poll complet pe tick = ~15 GET-uri). **SAFE**.

**F24. Bypass auth admin prin sufix** — `AdminSecretFilter.shouldNotFilter` sare peste căile care se
termină în `.js/.css/.html`; testat `/admin/status;.js`, `/admin/game/1/results;.js`, `%3B.js` → **403**
(firewall-ul Spring blochează). Nu e exploatabil; oricum ar fi **DSQ-RISK**.

**F25. Display name cu homoglife** (`DisplayNameValidator.java:28-45`, NFKC nu mapează chirilica):
`"Team Bеta"` (e chirilic) **acceptat** (200), pe când `"team  beta"` → 409. Impersonare ⇒
**DSQ-RISK**, nu folosim. Defensiv: botul nostru identifică echipele numai după `teamName`. (Am
restaurat display name-ul Alpha.)

**F26. Cheia demo Spectator** vede prețuri, financials și legăturile QUEUED furnizor→magazin→echipă
(live: `/game/state` cu spectator are `pricing` și `financials` pentru toate magazinele). Folosirea
unei chei care nu e a noastră pe serverul de competiție = **DSQ-RISK**.

**F27. `/game/state` expune flag-urile de vizibilitate** (`storeRevenueVisible`,
`storeRevenueSummaryVisible`, `supplierAssociationsVisible`, `GameController.java:94-96`) și
`auctionSettings` ⇒ botul poate detecta la start dacă organizatorii au deschis informații extra și
să le folosească automat (`financials` per magazin, `activeTeams` în `/suppliers`,
`/admin/supplier-links`). **SAFE**.

---

## 4. Informații despre rivali (B)

### 4.1 Ce se poate citi (setări implicite), verificat live

| Sursă | Conținut despre rivali | Frecvență |
|---|---|---|
| SSE `tick` / `GET /leaderboard` | per echipă: `score`, `balance`, `totalRevenue`, clasificare | fiecare tick |
| SSE `zone-stats` | toate magazinele: `rating` (double complet), `ownerTeam`, populații | fiecare tick |
| `GET /game/state` | owner + rating pentru toate magazinele; `pricing`/`financials` = `null` pentru rivali; `teamDisplayNames`; în LOBBY `lobbyTeams[].connected` (cine e conectat) | la cerere |
| `GET /stores/{rival}` | doar `id, name, rating, shelfCapacity, owner, financials:null` — **fără inventar/preț** (live) | la cerere |
| `GET /suppliers` | `usedCapacity` = Σ cantități ACTIVE (toate echipele); `activeTeams: null` | la cerere |
| SSE `auction` | high bid + leader pe rundă (la 250 ms) | AUCTION |
| Id-uri globale | id-urile de contract și de rundă sunt secvențe globale (live: Alpha 29, Beta 30) ⇒ golurile dintre id-urile tale = numărul de contracte trimise de alții | la fiecare tick |
| `DELETE /contracts/{id}` străin | „does not belong to this team” vs „not found” ⇒ oracol de existență (live). Redundant cu secvența; e o scriere — **GREY**, nu e nevoie | — |
| `/admin/supplier-links` | 403 pentru jucători (live) dacă flag-ul e oprit | — |

### 4.2 Reconstrucții (formule + validare)

- **Venit rival pe tick** = Δ`totalRevenue` (exact).
- **Cheltuială netă pe contracte** = Δ`totalRevenue` − Δ`balance` (= plăți noi − refund-uri). Live:
  Beta tick 4→5: Δbalance −6920, Δrevenue +2280 ⇒ 9200 = 80×23×5 (exact contractul semnat).
  Factorizând suma cu prețurile de listă (18,19,22,23,24 + oferte peste) și D ≤ D_max obții (qty, D).
- **Ce furnizor**: Δ`usedCapacity` la tick-ul următor pe furnizorul respectiv = qty-ul activat.
- **Inventar + valoare contracte**: `score − balance` = 18·inventar + Σ refund-uri. Când rivalul nu are
  contracte live (ex. după expirare), inventarul e exact: Beta final 4482 = 249×18 (live).
- **Prețul rivalului** (`reconstruct.py`): pentru fiecare magazin al rivalului,
  `customers = round(pop·r/Σr_owned)`, `pool = round(1,5·customers)`,
  `units = round(pool·max(0,1−p/R))`, cu rating-urile din `zone-stats` de la tick-ul anterior; caută p
  întreg (1..66, combinații pentru 2 magazine) cu `Σ p·units = Δrevenue`. Rezultat pe Jocul A: prețul
  real e printre candidați în **69/69** cazuri; Beta (1 magazin) unic în 20/21 tick-uri după intersecția
  pe 3 tick-uri (prețul e persistent); Epsilon (2 magazine, 2 zone) unic 19/21; Alpha — ambiguitate doar
  65 vs 66 la magazinul care nu vinde (echivalente). Limitare: presupune că rivalul a servit toată
  cererea (stoc nelimitativ); dacă `Δrating` din fulfillment arată < 100%, folosește
  `units ≤ willing` ca inegalitate.
- **Fulfillment rival**: în zonele unde doar rivalul vinde, `Δrating` = termenul de fulfillment ⇒
  `sold/willing` exact (de ex. +0,004 ⇒ 100%, −0,04 ⇒ 0%) ⇒ știi dacă e în stockout.

Impact: putem urmări în timp real prețurile tuturor rivalilor și calibra prețul nostru față de media
zonei (termenul de rating) fără vizibilitate publică. **SAFE** (doar API documentat), încredere mare.

---

## 5. Recomandări concrete pentru bot

1. **Start PLAYING**: numără `CLOSED`; la ultimul, polling `GET /game/state` la ~20 ms și trimite
   contractele imediat (tick 0). Nu aștepta `tick`.
2. **Tick 1**: preț 66 (≥ R, calculează `ceil(k·avg listă)`) setat în AUCTION; coboară la prețul țintă
   imediat după evenimentul `tick` 1 (prima livrare e la tick 2).
3. **Contracte**: lanț cu cancel la `endTick−1` (vezi 03 pentru dimensionare); anulează orice contract
   încă QUEUED la `endTick−1`; planifică cancel-urile din evenimentul `contracts` (id-ul nu vine la submit).
4. **Pricing**: calculează optimul local (F11) și ajustează pentru termenul de rating folosind prețurile
   rivalilor reconstruite (§4.2); în zone-monopol ignoră rivalii (F14).
5. **Licitație**: snipe în ultimele ~100–200 ms (sub fereastra de 250 ms a SSE), cu marjă de latență
   măsurată; nu face bid-uri invalide (consumă cooldown); în ZONE_PARALLEL plasează și oferte de
   fallback mici.
6. **Final**: niciun contract nou la `c ≥ N−1`; golește inventarul (valorează doar 18).
7. **Detectează config**: flag-uri de vizibilitate, `D_max = max(1, min(N, floor(N·f)))`; dacă
   `D_max ≤ 1`, nu cheltui pe licitație.
8. Nu folosim: homoglife în display name, chei străine (Spectator), probing cu DELETE pe contracte
   străine, race-uri/abuz de rate-limit.
