# Critic C — Legalitate, robustețe, puncte oarbe

Rol: critic adversarial (dar corect) peste docs 01–05. Surse: `SpiceRush/docs/GAME_MANUAL.md`,
`SpiceRush/README.md`, deck-ul competitorilor `SpiceRush/docs/slides-competitors.html` (commit `b5efca4`),
codul Java (`ContractRefundCalculator.java`, `SimulationEngine.java`, `GameController.java`,
`GameService.java`), `application.yml`, `git log upstream/main`.
Script: `research/strategy/scripts/debate/critic-C/critic_c_checks.py` (stdlib, fără server, fără sim-ref).

---

## 0. Faptele noi care schimbă discuția (nimeni din 01–05 nu le-a folosit)

| # | Fapt | Sursă | De ce contează |
|---|---|---|---|
| N1 | **~20 de case, 3 runde punctate, scorurile se ADUNĂ** | deck slide 1, 14, 25 | Toate simulările „mixed N=8” sunt în regimul greșit. Cu 20 de echipe pe o hartă de 24 de magazine (max 2) suntem în **raritate**: cerere 40 sloturi vs 24 oferte. |
| N2 | **Clasamentul combinat folosește cea mai proastă clasificare din cele 3 runde**: unclassified → DNQ → DNS → DSQ, abia apoi scorul total | manual l.131; `GameService.java:1013` („Worst status across all rounds”) | Un singur DNQ sau DSQ în oricare rundă = sub toate echipele neclasificate, indiferent de scor ⇒ **pierzi top 7 / pitch-ul**. P(≥1 DNQ în 3 runde) = 5,9% la 2%/rundă, 14% la 5%/rundă (`critic_c_checks.py` §2). |
| N3 | **Top 7 intră la pitch (10 min + 5 Q&A), final = 0,7·concurs + 0,3·pitch**; grila: „strategy and reasoning, technical depth, results interpretation, Q&A” | deck slide 26 | Orice tactică GREY va fi explicată în fața juriului organizatorilor. Tacticile „murdare” pierd și puncte de pitch, nu doar risc de DSQ. |
| N4 | **DSQ e 100% discreționar**: `POST /admin/game/{id}/team/{id}/disqualify` cu `reason` text liber; `dsqReason` e public în `tick` | `AdminController.java:248`, manual l.127,148 | Nu există detecție automată; „legal” = ce consideră organizatorul legal când se uită la dashboard. Contează *amprenta vizibilă* a tacticii (preț 1, bid-uri fantomă uriașe, nume confuze). |
| N5 | **Harta de concurs NU e cunoscută; setările de joc nu sunt în API** (doar `auctionSettings`) — „The organizers provide the settings for your competition” | manual l.25, deck slide 9; `GameController.java:72-78` | `playingTicks`, `maxContractDurationFraction`, penalizarea de cancel, `demandElasticityK`, `DEMAND_PER_CUSTOMER`, parametrii de rating, strategia de licitație **nu se pot citi**. Botul trebuie să fie config-driven + să le infereze. |
| N6 | **Un singur stream per cheie — o deschidere nouă o înlocuiește pe cea veche**; stream-urile expiră după **30 min**; reconectări 12/min | manual l.155, `application.yml` (`stream-lifetime-ms 1800000`, `reconnects-per-minute 12`) | Două laptopuri / consola web cu aceeași cheie își „fură” stream-ul reciproc. O rundă lungă (licitație ~20+ runde × 10 s + T×2 s) poate depăși 30 min de la conectarea în LOBBY. |
| N7 | Organizatorii **patch-uiesc activ**: `82f6e7e` (zones[].storeIds, 4 dec) și `1144c9b` (docs, 4 dec), cu 1 zi înainte de finală | `git log upstream/main` | Probabilitate nenulă de alt patch (ex. formula de refund) până duminică; și serverul de producție poate rula alt commit decât local. |

---

## 1. Audit de etichete

Legendă etichetă proprie: **SAFE** / **SAFE-P** (sigur, dar *patchabil* ⇒ cere gardă runtime) /
**GREY** / **GREY→NU** (legal pe hârtie, dar EV negativ sau amprentă vizibilă ⇒ nu facem) / **DSQ-RISK**.

### 1a. Cazurile cerute explicit

| Tactică | Doc | Etichetă revendicată | Eticheta mea | Raționament |
|---|---|---|---|---|
| **Ciclu refund over-count** (sign → cancel la `endTick−1`) | 03 F1, 04 T1 | SAFE | **SAFE-P** | Formula e publicată de **două ori**: manual l.201–207 și deck slide 30 („Refund uses duration minus elapsed ACTIVE ticks… distinct from the scheduled endTick”). Exemplul din manual dă **refund 1.200 pentru livrări rămase în valoare de 1.000** (`critic_c_checks.py` §1) — over-count-ul e vizibil chiar în exemplul oficial, iar manualul justifică explicit: „queue time reduces deliveries while the full duration was prepaid”. Asta îl face *intenționat sau cel puțin acceptat*. Documentarea nu garantează însă că nu va fi reparat (N7) ⇒ gardă: compară delta de balance la primul cancel cu formula curentă vs. una pe `endTick` (diferă cu 2× în §5 al scriptului); dacă se potrivește varianta patch-uită → HOLD. Bonus de pitch: e o observație „am citit formula”, ușor de apărat. |
| **Cancel QUEUED la `endTick−1` pentru 80%** | 04 §5.3 | SAFE | **SAFE** | Nici măcar quirk: deck slide 30 „While QUEUED, refundable value is 800 regardless of time waiting”; codul (`ContractRefundCalculator:11`) dă 0 doar la `currentTick ≥ endTick`. E managementul corect al unui contract care nu se va activa. |
| **Dumping prădător** (preț 1 timp de ~15 tick-uri) | 02 #5 / §5c | GREY | **GREY→NU** | Preț 1 e permis (`1..1,000,000`), deci nu e încălcare tehnică. Dar: (i) **EV negativ la T≈50** (−0,1…−4%, doc 02), pozitiv doar la T≥100 *și* cu ~92–113k cash de ars; (ii) victima se apără complet cu scutul (doc 02 p5g); (iii) cu ~20 de echipe și scor însumat, a doborî **un** rival rareori schimbă rangul nostru; (iv) amprentă maximă pe dashboard (preț 1, stoc plin) + de explicat la pitch. Păstrăm doar **detecția și apărarea** (scut). Prețuri competitive normale (32–37 în jocuri lungi, doc 02 #4) rămân SAFE. |
| **Reconstrucția prețurilor rivalilor din leaderboard** | 04 T5, 05 E9 | SAFE | **SAFE** | Doar date publice difuzate tuturor (`tick.leaderboard.totalRevenue`, `zone-stats`). Inferența nu e acces neautorizat. Fragil doar tehnic (rivali multi-zonă / 2 magazine ⇒ ambiguitate; dacă `publicStoreVisibility` e on, devine inutil). |
| **Sniping în ultimele ms** | 01 S3, 04 T6, 05 E2 | SAFE | **SAFE** (dar fragil, vezi §2) | Manualul: „deadlines never extend… allow for latency” (l.86, l.361). Comportament normal de licitație cu termen fix. |
| **Bid-uri pe runde ZONE_PARALLEL pe care știi că nu le poți câștiga (plafonat) ca să sperii rivalii** | 04 F22 „descurajare” | GREY | **GREY→NU (aproape DSQ-RISK)** | E „shill bidding”: un bid pe care știi dinainte că serverul nu-l va onora, plasat ca să manipuleze alții. Mecanismul FALLBACK e documentat, intenția nu. Amprentă evidentă (bid uriaș, apoi FALLBACK/nevândut). Câștig mic (efect doar dacă e în zona noastră). |
| **„Conduci mai multe runde paralele, plătești max 2”** | 01 S10 | GREY | **SAFE dacă** fiecare bid e o ofertă pe care ai accepta-o; **GREY→NU** dacă sumele sunt umflate ca intimidare | Diferența e intenția și mărimea. Regulă de implementare: bid ≤ valoarea noastră reală pentru acel magazin. |
| **Cheia Spectator** | 04 F26, 05 E12 | DSQ-RISK | **DSQ-RISK** (cu nuanță) | Cheia demo nu există pe producție; a folosi orice cheie care nu ne-a fost emisă = acces neautorizat. Nuanță: README l.462 recomandă „Use Spectator for monitoring alongside a bot” — dacă organizatorii ne dau o cheie Spectator, o folosim **doar pentru ochii omului**, niciodată ca input în decizii (vede QUEUED links și prețuri pe care ceilalți nu le văd). |
| **Display name cu homoglife** | 04 F25, 05 E12 | DSQ-RISK | **DSQ-RISK** | Impersonare; clasicul motiv de DSQ. Extind: orice nume care seamănă cu altă echipă sau cu „admin/organizer”. |
| **Lovirea rate-limit-urilor** | 04 F23, 05 E11 | SAFE / DSQ-RISK | **SAFE** pentru 429 accidental onorat (manualul cere „honor Retry-After”); **DSQ-RISK** pentru spam deliberat (bid-uri, reconectări SSE, polling agresiv) pe un server comun cu ~20 de echipe | Cel mai probabil motiv real de DSQ pentru o echipă tehnică: botul intră în buclă de retry la 409/429 în timpul finalei și încarcă serverul. Cere backoff + plafon global de request-uri în client. |

### 1b. Restul exploit-urilor/strategiilor din 01–05

| ID | Tactică | Etichetă doc | Eticheta mea | Notă |
|---|---|---|---|---|
| 01 S1 | Răbdare + preferință pentru magazine valoroase | SAFE | SAFE, dar **greșită la ~20 echipe** | Validată pe N≤12. La N=20 răbdarea ⇒ DNQ (N2). Vezi R1. |
| 01 S2 | Fereastră anti-DNQ | SAFE | SAFE, **prioritatea #1** | |
| 01 S4 / 05 E3 | Bid = max(cash rival eligibil)+1 | SAFE | SAFE | Folosit corect doar târziu (rivali săraci); devreme e ~100k. |
| 01 S5 | Țintește magazine multi-zonă | SAFE | SAFE | Numele (Malachite etc.) sunt doar Default; calculează din `zones[].storeIds` (noul patch). |
| 01 S6 | Ignoră shelf-ul | SAFE | SAFE-P (map) | Pe o hartă cu shelf mic devine fals; calculează, nu presupune. |
| 01 S7 / 03 F4 | Rezervă working capital 20–35k | SAFE | SAFE | Valoarea depinde de T, prețuri furnizori, populații ⇒ calculată. |
| 01 S8 | T<20 ⇒ bid minim | SAFE | SAFE | Cere cunoașterea `D_max` (probe, vezi §2). |
| 01 S9 / 05 E7 | Floor bids în ZONE_PARALLEL | SAFE | SAFE | Bid mic real, onorabil = normal. |
| 01 S11 | Price-driving pe boți reactivi | SAFE | SAFE (marginal) | Risc să rămâi lider; la scor însumat cu 20 de echipe câștigul relativ e mic. |
| 01 S12 | Intri în zona-monopol a liderului | SAFE | SAFE (marginal) | Identificarea „liderului” la licitație e speculativă cu 20 de echipe. |
| 01 S13 | Denial defensiv | SAFE | SAFE | Diferență MC <2% — nu prioritar. |
| 02 #1 | Preț ≈ (R+c)/2 | SAFE | SAFE-P (k) | R depinde de `k` neexpus ⇒ estimare online. |
| 02 #2 | Monopol de zonă | SAFE | SAFE | |
| 02 #3 / 04 T3 / 05 E1 | Scut ≥ R cu raft gol | SAFE | SAFE | Documentat (manual l.266: „not a stockout”). Robustificare: vezi §2. |
| 02 #4 | Război de rating în jocuri lungi | SAFE | SAFE | |
| 02 §5b | Magazin-momeală | respins | respins | De acord. |
| 02 §5d / dilutare | Inferență din propriul rating | SAFE | SAFE | |
| 03 F2 | Ofertă listă+1, split, submit imediat | SAFE | SAFE | Fragil la escaladare (§3). |
| 03 F3, F5 | Dimensionare q, end-game | SAFE | SAFE | F5 cere `playingTicks` — neexpus! |
| 03 hogging | Ocupi capacitate fără nevoie | SAFE (dezastruos) | GREY→NU | EV negativ; amprentă de „supply denial”. |
| 04 T2 | Contracte la tick 0 | SAFE | SAFE | Polling ~20 ms (50 req/s) ≪ limita de 1000/s. |
| 04 T4 | Prețul rival la 0 ne distruge rating-ul | SAFE | SAFE (de apărat) | Risc real cu ~20 echipe slabe (playbot fără preț vinde la 0). |
| 04 F20 | Oracol high-bid din mesajul de eroare | SAFE/GREY | SAFE | Consumă cooldown; folosit rar. |
| 04 DELETE străin | Oracol de existență contracte | GREY | **GREY→NU** | Scrieri pe resursele altora, vizibile în log. Inutil. |
| 04 F24 | Bypass auth admin | DSQ-RISK | DSQ-RISK | Nici măcar test pe producție. |
| 05 E4/E5/E6 | Rivali plafonați, playbot-uri care se autoelimină, dead stores | SAFE | SAFE | |
| 05 E8 | Ocupi furnizorul ieftin cu ACTIVE lungi | SAFE | SAFE dacă vinzi marfa | Altfel = hogging. |
| 05 E10 | Blocker store (preț ≥ R, rating 3 înghețat) | GREY | **GREY→NU** | Arde un slot din 2; anti-competitiv vizibil; câștig relativ mic. |
| — | Coordonare cu alte echipe (preț fix, bot sacrificial, chei împrumutate) | DSQ-RISK | DSQ-RISK | |

---

## 2. Matrice de fragilitate (top recomandări × ce le strică)

Coloane: ce schimbare de setări/patch strică recomandarea, și ce trebuie să fie **adaptiv la runtime**.

| Recomandare | playingTicks | maxContractDurFraction | cancel penalty | demand k / DEMAND_PER_CUSTOMER | initialRating / rating params | ZONE_PARALLEL | publicStoreVisibility / exposeQueuedDemand | Altă hartă | Patch server | Adaptiv la runtime |
|---|---|---|---|---|---|---|---|---|---|---|
| R1 Anti-DNQ (primul magazin sigur) | — | — | — | — | — | FALLBACK posibil ⇒ floor bids pe toate rundele dorite | — | **critic**: raport stores/echipe | — | număr echipe din `lobbyTeams`/leaderboard, nr. magazine din `/game/state` ⇒ alege regimul (surplus vs raritate) |
| R3 Preț ≈ (R+c)/2 | optimul coboară la T mare (02 #4) | — | — | **R = k·avg_list**: k≠3 mută optimul | ratingDeltaScale schimbă greutatea termenului de preț | — | dacă vizibil, citește prețurile direct | avg_list diferit | — | estimează R din perechi (preț, unități vândute) când stocul nu e limitant; `T` din config |
| R4 Supply q = cerere willing | — | D_max schimbă ritmul | — | **direct** (maxDemand, willing) | rating ⇒ cota | — | `queuedQuantity` ajută | shelf mic ⇒ cap | — | corectează q din vânzări reale tick cu tick |
| R6 Ciclu refund | **D_max = floor(T·f) ≥ 3** necesar; T<30 ⇒ inutil | idem | **p ≥ 50% ⇒ HOLD** (script §5) | — | — | — | — | — | **formula pe endTick ⇒ câștig 0** | probe D_max (POST cu durată mare ⇒ 400 „naming the limit”); p și formula din primul refund |
| R7 Coada: listă+1, split, tick 0 | — | — | penalizarea pe QUEUED anulate | — | — | — | `exposeQueuedDemand` = vezi coada | furnizori diferiți | ordine de activare | urmărește `usedCapacity`; dacă nu se activează 2 tick-uri ⇒ crește premium sau schimbă furnizorul |
| R8 Scut cu raft gol | — | — | — | **ceil(k·avg) greșit dacă k≠3** | — | — | — | — | — | **folosește un preț mult peste orice R plauzibil** (ex. 10×avg_list; ≤1.000.000). Termenul de preț se aplică doar magazinelor care vând (`SimulationEngine.java:520-533`), deci prețul uriaș nu costă rating. Revii la preț normal în tick-ul în care sosește prima livrare |
| R9 Snipe | — | — | — | — | — | închidere pe ordinea high-bid; alt timing | — | — | poll interval ≠ 250 ms | RTT p95 + offset ceas; **offset-ul din primul OPEN e biasat cu până la ~257 ms în sensul care te face să întârzii** (script §4) ⇒ prima rundă cu marjă mare, apoi `min` peste eșantioane |
| R10 Endgame (nimic nou la c ≥ N−1) | **N neexpus în API** | — | — | — | — | — | — | — | — | N din config de la organizatori; fallback: interval de încredere din D_max·(1/f) și oprire conservatoare |
| Rezervă working capital | scalează cu T | D_max (prepay pe d tick-uri) | — | populații | — | — | — | prețuri furnizori | — | calculat, nu constant 20/30k |
| Valoare magazin Σ P_z/n_z | scalează cu T | — | — | — | initialRating egal pt toți | batch-uri deterministe pe zone | — | **total** | `storeIds` (nou) | recalculat la fiecare joc din API; ignoră numele din docs |
| Reconstrucție prețuri rivali | — | — | — | folosește k | folosește rating | — | inutilă dacă vizibil | multi-zonă ⇒ ambiguu | dacă `totalRevenue` dispare din leaderboard ⇒ moare | detectează flag-urile din `/game/state` (04 F27) |

Concluzie fragilitate: **toate** recomandările economice (preț, q, cicluri, endgame) depind de parametri pe care API-ul nu-i expune. Docs 01–05 au calibrat pe default-uri locale (T=50, k=3, p=20%, f=0,1, 8 zone/24 magazine). Botul trebuie să aibă un fișier `competition.yaml` (completat duminică dimineață din setările anunțate) + estimatori online care suprascriu default-urile când observațiile contrazic config-ul.

---

## 3. Puncte oarbe (ce n-a analizat nimeni)

1. **Regimul real e ~20 de echipe, 3 runde, clasificare „worst-of”** (N1, N2). Recomandarea centrală din 01 (răbdare, P(1)=36% la N=8) e validată în regimul greșit. Cu 20 de echipe pe 24 de magazine, cel mult 4 echipe pot avea 2 magazine (script §3). Politica trebuie să fie: **primul magazin cu probabilitate ≈1**, al doilea doar oportunist. Un DNQ în runda 2 anulează două runde perfecte.
2. **Organizatorii vor alege probabil o hartă mai mare pentru 20 de echipe** — tot ce e calibrat pe Default (Malachite 800, Sandfire 18/593) e exemplu, nu parametru.
3. **Setările nu sunt în API** (N5): endgame-ul din 03 F5 și 04 §5.6 presupune N cunoscut. Fără N, „niciun contract la c ≥ N−1” nu poate rula. Trebuie config + inferență (D_max prin probe la start).
4. **Un stream per cheie** (N6): dacă al doilea laptop pornește botul sau cineva deschide Player Console cu cheia echipei, botul rămâne orb (și ambele instanțe pot trimite contracte duble). Regula: **un singur runner**; al doilea laptop = standby rece, pornit manual doar dacă primul moare; monitorizare doar prin REST read-only sau Spectator (dacă ni se dă).
5. **Expirarea stream-ului la 30 min + reconectări 12/min**: dacă ne conectăm devreme în LOBBY duminică, stream-ul moare în mijlocul licitației. Reconectare cu backoff, re-citire `/game/state`, reconciliere contracte din snapshot-ul `contracts`. Nicio buclă de reconectare rapidă (consumă bugetul de 12 și devine „spam”).
6. **Scrieri incerte / idempotență** (deck slide 6: „an uncertain write may already have succeeded”): un `POST /contracts` cu timeout re-trimis orbește = contract dublu plătit (prepay întreg). Id-ul nu vine la submit (04 §5.3), deci după timeout **aștepți evenimentul `contracts`** înainte de retry. La fel pentru bid-uri (cooldown + ALREADY_LEADING).
7. **Crash recovery**: nu există `GET /contracts`; planul de cancel la `endTick−1` trebuie reconstruibil din snapshot (`startTick`, `endTick` sunt în detaliile contractului). Persistă starea pe disc (ex. JSON la fiecare tick) ca restartul să nu piardă: prețul-țintă, estimatorii de R, cancel-urile programate.
8. **`GAME_RESET` și reluări**: organizatorii pot reseta/anula o rundă (manual l.69, l.89). Botul trebuie să curețe starea locală la `GAME_RESET` și la schimbarea `gameName`.
9. **Timing-ul primului tick** (04 T2: tick 1 la o fază aleatoare, ~514 ms după PLAYING la 1000 ms): pe producție intervalul poate fi altul; strategia „trimite la tick 0 cu polling de 20 ms” e robustă, dar trebuie să trateze 409 `WRONG_PHASE` cu retry scurt, **nu** buclă fără plafon.
10. **Offset-ul de ceas în prima rundă** (script §4): calibrarea din 01 folosește evenimentul OPEN; pentru prima rundă OPEN vine cu ~257 ms întârziere ⇒ offset supraestimat ⇒ bid-ul pleacă *mai târziu* decât crezi ⇒ `ROUND_EXPIRED` ⇒ potențial DNQ. Prima rundă: marjă ≥ 500 ms sau bid normal, nu snipe.
11. **Ce se întâmplă dacă toată lumea copiază „optimul”**:
    - *Toți snipe-uiesc*: licitația devine first-price sigilat; câștigă valoarea, nu viteza; în plus ~20 de boți lovesc lock-ul de licitație în aceleași 100 ms ⇒ latența crește exact la deadline ⇒ unele bid-uri devin `ROUND_EXPIRED`. Pentru magazinul „trebuie” (anti-DNQ), un bid ferm devreme + snipe doar ca top-up.
    - *Toți oferă listă+1 pe furnizorul ieftin*: escaladare (listă+2, +3…) și contracte blocate QUEUED; ciclul de refund își pierde mai des slotul (reintră în coadă la 3 tick-uri în loc de 4). Adaptiv: cost efectiv = preț oferit / P(activare), compară cu furnizorul următor.
    - *Toți pricing ~44*: termenul de preț ≈ 0, rămâne doar cota din rating ⇒ monopolul și fulfillment-ul decid; nimic nu se strică.
    - *Toți folosesc scutul*: neutru.
12. **Rivali iraționali** (playbot fără preț ⇒ vinde la 0 dacă are stoc; 04 T4: −0,085/tick pentru noi): cu ~20 de echipe, unele vor face asta. Detectează (reconstrucția de preț dă ~0) și preferă zone fără astfel de vecini în rundele 2–3.
13. **Învățare între runde**: deck slide 25 permite modificarea codului între runde. Runda 1 trebuie să logheze tot (licitații, prețuri reconstruite, cozi) pentru modelarea rivalilor în rundele 2–3. Nimeni n-a propus pipeline-ul de log → analiză în pauză.
14. **Cele două magazine proprii**: în aceeași zonă împart populația între ele și își influențează reciproc termenul de preț; în ZONE_PARALLEL sunt în același batch (concurează pentru același buget). Implicit: zone diferite, excepție doar denial deliberat (01 S13).
15. **Pitch-ul** (N3): top-7 au Q&A cu organizatorii; o strategie „curată + bine argumentată” (citire formulă, estimare online, anti-DNQ) aduce puncte; „am doborât rating-ul rivalului cu preț 1” poate costa puncte sau atrage DSQ retroactiv.
16. **Laptop/rețea**: deck slide 24 „Keep the laptop powered, the bot running, and the event stream connected”. Dezactivează sleep (`caffeinate`), alimentare, rețea de rezervă (hotspot) cu re-calibrare RTT la schimbare.

---

## 4. Top 10 recomandări (câștig estimat × încredere × legalitate)

| Rang | Recomandare | Câștig | Încredere | Legal | Notă |
|---|---|---|---|---|---|
| 1 | **Zero clasificări în 3 runde**: anti-DNQ strict (primul magazin cu P≈1, adaptiv la raportul magazine/echipe), nicio tactică GREY | evită pierderea top 7 (catastrofal) | mare | SAFE | N2: worst-of; 2%/rundă ⇒ 5,9% risc total |
| 2 | **Robustețe operațională**: un runner/cheie, SSE reconnect cu backoff (≤12/min), expirare 30 min, reconciliere din snapshot, scrieri idempotente, stare persistată, `GAME_RESET`, plafon global de request-uri | evită runde pierdute / contracte duble | mare | SAFE | N6, puncte 4–8 |
| 3 | **Config + inferență de setări**: `competition.yaml` + probe `D_max`, penalty și formula din primul cancel, R online, tick interval din evenimente | precondiție pentru 4–10 | mare | SAFE | N5 |
| 4 | **Preț ≈ (R+c)/2 cu R estimat online**, monopolul ignoră rivalii | +8…+33% NW | mare | SAFE | doc 02 #1, #2 |
| 5 | **Dimensionare q la cererea willing prognozată + working capital calculat** | evită −100k+ | mare | SAFE | doc 03 F3, F4 |
| 6 | **Evaluare magazine Σ P_z/n_z din `zones[].storeIds`**, preferă multi-zonă / zone puțin disputate, cele 2 magazine în zone diferite | mare (diferențe 2×) | mare (mecanism), medie (rivali) | SAFE | doc 01 S5 |
| 7 | **Ciclul refund cu gardă runtime** (+ cancel QUEUED la `endTick−1`) | +26…+35k la T=50 | mare (cod+manual), medie (patch) | SAFE-P | doc 03 F1, 04 T1 |
| 8 | **Coadă: listă+1, split, contracte la tick 0**, cu ieșire adaptivă la escaladare | +25…+72k vs naiv | medie | SAFE | doc 03 F2, 04 T2 |
| 9 | **Scut cu raft gol la preț foarte mare** (nu `ceil(k·avg)`) + price-to-stock | +0,5…+4k | mare | SAFE | robust la k necunoscut |
| 10 | **Licitație time-aware + snipe calibrat** (marjă mare în prima rundă, bid ferm devreme pe magazinul anti-DNQ, niciun bid invalid) + cash-ceiling târziu | magazine mai ieftine | medie (rețea necunoscută) | SAFE | doc 01 S3/S4, 04 F19 |

Sub linie (SAFE, dar prioritate mică): reconstrucția prețurilor rivalilor (util mai ales pentru log/analiză între runde), denial defensiv, price-driving, intrarea în zona liderului, endgame fin (după ce N e sigur).

---

## 5. NU face

1. **Display name cu homoglife** sau care seamănă cu altă echipă / organizatorii — DSQ-RISK.
2. **Orice cheie care nu ne-a fost emisă** (demo Spectator, chei ale altora); date Spectator ca input în decizii — DSQ-RISK.
3. **Spam peste rate-limit**: bucle de retry fără backoff, reconectări SSE repetate pentru snapshot-uri, polling agresiv; ignorarea `Retry-After` — DSQ-RISK.
4. **Bid-uri fantomă în ZONE_PARALLEL** (runde pe care știi că nu le poți onora, ca intimidare) — shill bidding.
5. **Dumping prădător la preț 1** — EV negativ la T≈50, apărabil, amprentă vizibilă, cost la pitch.
6. **Blocker store** și **supply hogging** fără vânzare — ard sloturi/cash, anti-competitiv vizibil.
7. **`DELETE` pe contracte străine** (oracol de existență), probe pe `/admin/*`, bypass-uri de auth.
8. **Coordonare cu alte echipe** (prețuri fixate, bot sacrificial, împrumut de cheie/laptop).
9. **Două instanțe de bot / consola web pe aceeași cheie** în timpul rundei.
10. **Hardcodarea hărții Default sau a default-urilor** (T=50, k=3, p=20%, f=0,1, 66, 18) — harta și setările de concurs sunt necunoscute.
11. **Snipe „la limită” în prima rundă** sau pe magazinul anti-DNQ fără bid ferm anterior.
12. **Bid-uri „de test”** în licitație (consumă cooldown-ul de 500 ms).
13. **Retry orb după timeout la `POST /contracts`** (risc de contract dublu preplătit).

---

## 6. Reproducere

```sh
python3 -I "research/strategy/scripts/debate/critic-C/critic_c_checks.py"
```
Verifică: (1) exemplul din manual l.205–207 ⇒ refund 1.200 > 1.000 valoare rămasă; (2) compunerea
DNQ pe 3 runde; (3) raritatea la ~20 echipe pe 24 de magazine; (4) biasul de offset în prima rundă;
(5) delta de refund așteptată la primul cancel (formula curentă vs. patch pe `endTick`) și pragul
de penalizare la care ciclul nu mai bate hold-ul (p ≥ 50%).
