# 02 — Cerere, preț și dinamica rating-ului (faza PLAYING)

Autor: agent de research „pricing & rating". Toate cifrele provin din scripturile din
`research/strategy/scripts/pricing/`. Acestea rulează pe simulatorul Python validat
(`sim-ref/bot/training/simulator`, același cod pentru shopping și re-rate ca `SimulationEngine.java`).
Exemplul lucrat din manual este reprodus exact (3.013889 / 2.981778, `p8_java_vs_manual.py`).

Rulare:
```bash
source "/Users/vic/Documents/hackathon sap/sap-hackathon/bot/training/.venv/bin/activate"
cd "/Users/vic/Documents/hackathon sap/sap-hackathon/research/strategy/scripts/pricing"
export PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref:$PWD"
python p1_static_optimum.py   # (p2…p9 la fel; p3/p4/p5 acceptă litere de secțiune: python p5_zone_avg_manipulation.py a)
```

Model comun (`market.py`): aprovizionarea este idealizată („oracle”): livrăm exact cererea dispusă
(willing demand) prognozată, limitată de raft, la costul unitar `c`. Livrarea are loc înainte de
shopping, ca la pasul 2 din tick. Profitul este delta de net worth: venit − cost marfă + 18 × stoc
rămas. Contractele și lag-ul de livrare țin de alt agent. Aici le tratăm doar parametric (`c` ∈ {18, 21.86, 24}).

Notații: `R = k × avg(supplier price) = 3 × 21.857 = 65.571`, `M = round(1.5 × customers)`,
`willing(p) = round(M × (1 − p/R))` (rotunjire Java half-up).

---

## TL;DR — top 5

| # | Concluzie | Impact (default, T=50) | Etichetă | Încredere |
|---|---|---|---|---|
| 1 | Prețul optim nu este R/2 ≈ 33. Este **(R + c)/2 ≈ 42–45**, pentru că manualul ignoră costul mărfii. Raftul aproape niciodată nu limitează la acest preț. | +8…+33% NW față de const 33 pe harta default (p9), +14…+32% la monopol (p2c) | SAFE | mare |
| 2 | **Monopolul de zonă** (un singur magazin deținut în zonă) ia 100% din clienți indiferent de rating. Rating-ul devine complet irelevant. | 291.6k față de 146.4k (2 magazine) față de 73k (4 magazine), zona 450, T=50 (p2a) | SAFE | mare |
| 3 | **Scutul de preț**: `price = ceil(R) = 66` cât timp raftul e gol (cererea dispusă este 0, deci ajustarea de rating este 0). **Price-to-stock**: `p ≥ R(1 − S/M)` când stocul e mic. | −0.04 rating/tick evitat; +1.7…+3.4% NW (p6). Scutul anulează și un atac de dumping (p5g). | SAFE | mare |
| 4 | **Războiul de rating** contează puțin în 50 de tick-uri: politica optimă (DP) aduce +0.3…+0.6% față de 42 constant. În jocuri lungi (T≥200) contează mult: optimul coboară la 32–37, câștig de +5…+26% față de un rival@42 (mai mult față de rivali ieftini). | p3a, p4b, p9 | SAFE | mare |
| 5 | **Dumping-ul prădător** exploatează termenul de preț, care este **nemărginit în jos**. Prețul 1 timp de ~15 tick-uri prăbușește rivalul la 0.5. Câștig de +10% (T=100) până la +36…+90% (T=200), dar pierde la T=50 și cere ~92–113k cash. Rivalul se poate apăra complet cu scutul. | p5a/e/f/g | GREY | mare (mecanism), medie (aplicabilitate) |

---

## Q1 — Prețul optim cu limită de stoc, cost unitar și fulfillment

**Mecanism.** Manualul, secțiunea „How Customers Shop”, spune: „revenue peaks around half the
reservation price”. Asta este adevărat doar pentru *venit*, nu pentru *profit*. Profitul pe tick este
`(p − c) × min(S, willing(p))`. Fără limită de stoc, optimul este **p\* = (R + c)/2**, iar cantitatea
vândută este `M(R − c)/(2R)`, adică doar **36% din cererea maximă** (pentru c=18).

Tabel (`p1_static_optimum.py`, Q1a), p\* exact pe întregi:

| c | 0 (doar venit) | 18 | 21.86 | 24 |
|---|---|---|---|---|
| p\* | 32–33 | **42** | 44 | 45 |

Curba de profit a unui monopolist din Sandsong (M=675, c=18, Q1d) este foarte plată în jurul optimului:
p=39 → 5754, p=42 → 5832, p=45 → 5724 pe tick. La p=33 (indicația din manual) profitul scade la 5025 (−14%).

**Raftul limitează?** Nu, cu setările default. Raftul ar limita doar dacă
`customers > shelf × 2R / (dpc × (R − c)) = 1.84 × shelf`. Asta nu se întâmplă pentru nicio pereche
zonă–magazin, nici măcar la monopol (0/29, Q1c). Singura excepție este Badlands Spice Vault ca monopol
pe ambele zone (M=1185, raft 400): acolo p=44 în loc de 42 (Q1b, p7 Q7d). Raftul începe să limiteze în
masă doar dacă organizatorii pun `DEMAND_PER_CUSTOMER ≥ ~2.5–3` (la dpc=3: 25/29 perechi, Q1c). În acel
caz regula devine prețul de golire a stocului, `p = R(1 − S/M)`.

**Termenul de fulfillment.** Dacă stocul S este sub `willing(p_target)`, ridică prețul la
`p_clear = R(1 − S/M)`. Exemplu cu S=30 și M=300 (p6 Q6c): la p=42 venitul este 1260 și rating-ul
scade cu −0.026. La p=59 venitul este 1770 și rating-ul crește cu +0.004. Varianta cu preț ridicat
domină strict, inclusiv în zone disputate. Penalizarea de preț la p_clear (~−0.007) este mai mică
decât penalizarea de stockout.

**Parametric.** `p* = (k × avg_wholesale + c)/2` (p3e): k=2 → 31, k=4 → 53, k=5 → 64. Se calculează
la runtime din `GET /suppliers`.

Etichetă: **SAFE**. Încredere: mare.

---

## Q2 — Monopol față de zonă disputată

**Mecanism.** Clienții se împart doar între magazinele *deținute* (`SimulationEngine.java:384-396`):
`customers = round(pop × r / Σr)`. Cu un singur magazin deținut în zonă, magazinul primește `pop`
clienți pentru orice rating. Termenul de preț este zero, pentru că trebuie ca ≥2 magazine să vândă
(`:552`). Concluzie: **pentru un monopolist single-zone, rating-ul și fulfillment-ul nu contează deloc.**
p2 Q2b: rating inițial 0.5, 3.0 sau 5.0 dă identic 291,600. Un monopolist care livrează doar 50% din
cerere ajunge la rating 2.23, dar cererea lui rămâne neschimbată.

Profit (NW delta, c=18, p=42, pop 450, `p2_monopoly_vs_contested.py` Q2a):

| structura zonei | T=16 | T=50 | T=100 | T=200 | T=500 |
|---|---|---|---|---|---|
| monopol | 93k | **292k** | 583k | 1.17M | 2.92M |
| + 1 magazin rival *mort* (deținut, fără stoc) | 49k | 179k | 427k | 938k | 2.51M |
| 2 magazine active @42 | 47k | 146k | 293k | 586k | 1.46M |
| 4 magazine active @42 | 23k | 73k | 146k | 292k | 731k |

Observații:
- Profitul scade aproximativ ca 1/n cu numărul de magazine active. Monopolul valorează 2× față de un duopol.
- Un **magazin mort** (deținut, dar fără preț sau stoc) fură clienți proporțional cu rating-ul. Rating-ul
  lui scade cu −0.04/tick, de la 3.0 la 1.0 în 50 de tick-uri. Asta costă 39% din profitul de monopol
  la T=50. Bot-ul de referință (`playbot`) cu default `--contract-dur 20` depășește cap-ul de 5 tick-uri
  al unui joc de 50 de tick-uri. Contractul primește 400, așa că bot-ul nu stochează și nu pune preț
  niciodată: este exact un magazin mort.
- Valoarea unei zone-monopol pe tick (p2 Q2d, c=18): Sandsong 5832, Sandgrouse 5184, Sunflare 5040,
  Flint 4536, zonele de 290 → 3750, Aloe 2856. Pentru agentul de licitație: valoarea de blocare a
  celui de-al doilea magazin din zonă ≈ diferența monopol − duopol ≈ 145k la T=50 (Sandsong). Merită
  doar dacă altcineva ar cumpăra acel magazin. Un magazin nedeținut nu ia clienți.
- Monopolistul trebuie să pună **p\* = (R+c)/2** (42/44/45 pentru c=18/21.86/24). Cu R/2=33 pierde
  14%/24%/32% (Q2c).

Etichetă: **SAFE** (comportament documentat). Încredere: mare.

---

## Q3 — Războiul de rating în zone disputate

**Mecanism.** `localPriceDelta = (avg − p)/avg × 0.05`, ponderat cu unitățile vândute. Fulfillment-ul
adaugă cel mult +0.004/tick (`:508-517`, `:519-545`). Un rating mai mare înseamnă o cotă mai mare de
clienți, deci efectul se compune în timp.

Fapte cantitative:
- Cu prețuri „normale” (±10% față de medie), efectul este de ±0.005/tick, adică **±0.25…0.35 rating în
  50 de tick-uri** (p3 Q3b: noi@30 față de rival@42 → 3.52 față de 2.65; noi@40 față de 42 → 3.26 față
  de 3.14). Ipoteza „3.0 → 5.0 în 50 de tick-uri” cere un preț ≈ 0 timp de ≥37 de tick-uri, deci este nerealistă.
- **Asimetrie:** suma ponderată cu unități este zero (`Σ u_i·d_i = 0`). Magazinul scump vinde mai puține
  unități, deci **pierde mai mult rating decât câștigă cel ieftin**. T=200: noi@30 urcăm +1.77, rivalul@42 coboară −2.64.

Cel mai bun preț constant față de un rival fix, plus câștigul față de 42 constant (c=18, `p3_rating_war.py` Q3a):

| rival | T=16 | T=50 | T=100 | T=200 | T=500 |
|---|---|---|---|---|---|
| 1 rival@42 | 42 (+0%) | 40 (+0.3%) | 39 (+1.3%) | 37 (+4.8%) | 32 (+26%) |
| 1 rival@33 | 41 | 40 (+0.5%) | 39 (+2%) | 36 (+8.6%) | 32 (+58%) |
| 1 rival@27 (playbot 1.2×) | 41 | 40 (+0.8%) | 38 (+4.2%) | 34 (+29%) | 30 (+94%) |
| 3 rivali@42 | 43 | 39 (+0.9%) | 38 (+2.9%) | 35 (+9.6%) | 28 (+48%) |

**Echilibrul simetric** al jocului cu prețuri constante, prin best-response iterat (p3 Q3d, c=18):
2 magazine → 42/40/39/37/32 pentru T=16/50/100/200/500; 4 magazine → 43/39/~37/~34/28. Pentru c=21.86,
echilibrul este cu ~2–3 mai sus.

**Politica dinamică optimă** (DP pe stările (rating noi, rating rival), reluată exact în engine,
`p4_endgame_dp.py` Q3/Q4b):
- T=50 față de rival@42: drumul de preț este 39 → 40 → 41 → 42, rampă lină. Câștigul este +0.31% față de cel mai bun constant.
- T=100: 37 → 41, +0.67%.
- T=200: pornește la 25, apoi crește treptat până la 41. Câștig +3.8%, iar rivalul ajunge la 2.06.
- Forma politicii: **undercut proporțional cu tick-urile rămase**, rampă până la p\* la final.
  Regula empirică `δ = min(12, round(L/18))` (L = tick-uri rămase) bate 42 constant pe harta întreagă
  în toate scenariile (p9: +0.3…+2% la T≤50, +6…+23% la T=200).

**Sensibilitate la setările organizatorilor** (p3e, T=50 / T=200, câștig față de p\* static):
ratingDeltaScale=0.15 → +3.2% / +37% (cu p\*=37/34). Scale 0.01 → 0%. Setări de reward/penalty mai mari → ~0.

Concluzie: în jocul default de 50 de tick-uri, războiul de rating valorează sub 2%. Merită făcut, dar
nu este decisiv. Prețul ~40 în zone disputate este suficient. Pentru T≥200 sau ratingDeltaScale mai
mare, devine strategia principală.

Etichetă: **SAFE**. Încredere: mare (modelul presupune aprovizionare perfectă pentru toți).

---

## Q4 — Endgame: lichidare și momentul trecerii la prețul static

- **Ultimul tick:** rating-ul viitor nu mai contează. Un stoc rămas valorează 18 (`v` = cel mai ieftin
  furnizor), deci se maximizează `p × sold + 18 × (S − sold)`. Optimul este **max((R+18)/2, p_clear) ≈ 42**,
  **indiferent cât de mare e stocul** (p4 Q4a: S=400 → tot 42, NW 9792; un fire-sale @25 dă doar 8502).
  **Nu se face lichidare sub ~42.** Fiecare unitate păstrată valorează 18, iar coborârea prețului
  sacrifică marja pe toate unitățile vândute oricum.
- **Momentul trecerii:** +0.1 rating valorează ~48/tick într-un duopol de 400 de clienți (p4 Q4c). Un
  undercut de 4 pentru un tick costă 72 și aduce ~+0.0047 rating, deci se amortizează abia dacă mai
  sunt ≳30 de tick-uri. Rotunjirea clienților la întreg face câștigul „în trepte” (Q4c: un tick la 38
  nu schimbă niciun client). Practic, DP-ul arată că ultimele ~10–20% din tick-uri trebuie să fie la
  p\*, iar regula `δ = round(L/18)` ajunge automat la δ=0 pentru L<9.
- Ultimul tick folosește întotdeauna p\* calculat cu `c = 18` (valoarea de inventar), nu cu costul de
  achiziție, care este sunk. Comenzile pentru final se aliniază ca să nu rămână stoc cumpărat cu c>18
  (pierdere de c−18 pe unitate). Detaliile de aprovizionare țin de alt agent.

Etichetă: **SAFE**. Încredere: mare.

---

## Q5 — Externalități prin media zonei și manipulare

**Mecanism Java.** Media este ponderată cu unitățile *tuturor* vânzărilor din zonă, inclusiv cele la
preț 0 (`Sale` se creează pentru orice `take>0`, `:446`; venitul se adaugă doar dacă `price>0`, `:450`).
Media se calculează doar dacă vând ≥2 magazine *distincte*, iar două magazine ale aceleiași echipe se
numără (`:552`). Delta **nu este limitată**: maximum +0.05 (la preț→0), minimul nemărginit (`:529-533`;
p8 Q8c: medie 5, preț 42 → −0.37/tick).

### 5a. Rival care vinde la preț 0 (stoc fără preț setat)
p5 Q5b, noi @42: rivalul gratuit vinde 10 → rating-ul nostru crește cu doar −0.0006 net; 50 → −0.019;
100 → −0.042; 200 → −0.089 pe tick. Rivalul gratuit *câștigă* rating (+0.05 × pondere). În practică
este un efect tranzitoriu, cât timp un bot uită să pună prețul. Contramăsura este scutul (5d).
**SAFE** (de observat). Încredere: mare.

### 5b. „Ridicarea mediei” cu un magazin-momeală scump (2 magazine proprii în aceeași zonă) — RESPINS
Câteva unități la preț mare abia mișcă media ponderată cu unități: k=5 unități @64 duc media de la
38.62 la 39.33, adică +0.0009/tick pentru magazinul principal. Momeala însă își pierde clienții și ia
−0.03/tick. Rezultat la T=50: **−30% … −41% NW pe echipă** (p5 Q5c). Nici „momeala în pauză” nu merge
(−50%, clienții ei se pierd), nici prețuri împărțite 36/44 (−2.7%).

### 5c. Dumping prădător — **GREY**
Vindem la p=1 cu stoc complet K tick-uri, apoi trecem la p≈38–40. Media zonei se prăbușește și rivalul
ia −0.12 … −0.25/tick, accelerat pe măsură ce vinde mai puțin (anatomia din p5 a: 2.88, 2.75, 2.61 …
1.29 după 10 tick-uri; 0.5 după ~15). După atac: noi ~3.7, rivalul 0.5, deci cota noastră este ~88%.
Rivalul revine doar cu +0.004/tick.

Cel mai bun atac (p1, K, p2) față de cel mai bun preț constant (p5 Q5a, c=18):

| scenariu | T=50 | T=100 | T=200 | T=500 |
|---|---|---|---|---|
| 1 rival@42 | nu merită (+0.09%) | (1,15,39) **+10%** | (1,15,38) **+36%** | +30% |
| 1 rival@33 | nu | nu | (1,20,38) +25% | +36% |
| 3 rivali@42 | nu | (1,30,38) +14% | **+90%** | +78% |

Costuri și riscuri (p5 Q5e/f/g):
- Groapa maximă de cash este **−92k** (c=18) sau −113k (c=21.86). Atacul depășește strategia
  „constant 40” abia la tick-ul 87, respectiv 117. **La T=50 pierde** (−0.1…−4%). Un dump parțial
  (q unități/tick) este ineficient: q=100 duce rivalul doar la 2.08 în 20 de tick-uri.
- Cere ~300–400 unități/tick de aprovizionare pentru un singur magazin, adică o parte mare din
  furnizorul de 18 (593/tick).
- **Contra-joc complet: scutul.** Dacă victima pune 66 pe durata atacului, nu mai vinde, iar zona are
  un singur vânzător. Termenul de preț devine 0 pentru toată lumea, rating-ul victimei îngheață la 3.00,
  iar atacatorul doar arde bani. La T=100, atacatorul ajunge la 145k NW față de 282k dacă victima nu
  reacționa, și față de ~262k dacă n-ar fi atacat deloc. Reacția „coborâm și noi la 20” este proastă
  (149k față de 213k cu scutul).
- Riscul de DSQ: prețul 1 este explicit permis (`PricingService.java:59`, „price 1..1,000,000”). Este
  joc competitiv, nu o încălcare. Îl etichetez GREY pentru că exploatează asimetria formulei.
  *Coordonarea între echipe* (o echipă face dumping pentru alta, price-fixing) ar fi **DSQ-RISK** și
  trebuie evitată.

### 5d. Inteligență din propriul rating — **SAFE**
Fulfillment-ul nostru îl cunoaștem exact, deci `priceAdj = Δr − fulfil`, iar
`avg = p / (1 − priceAdj/0.05)`. Combinat cu delta `totalRevenue` a rivalului din leaderboard-ul
public (evenimentul `tick`), obținem unitățile și prețul rivalului: `u_r = (p·u + rev_r)/avg − u`,
`p_r = rev_r/u_r`. p5 Q5d recuperează exact rivalul (140 @ 35). Funcționează fără
`publicStoreVisibility`. Limite: inferența nu merge când rating-ul este la clamp (0.5 sau 5.0), iar
rivalii cu magazine în mai multe zone dau mai multe necunoscute. Este și detectorul pentru dumping:
o medie dedusă ≪ prețul nostru înseamnă că trebuie activat scutul.

---

## Q6 — Asimetria penalizării de stockout: scutul de preț

**Mecanism.** Cererea se calculează și pentru un magazin fără stoc, pentru că `putIfAbsent` adaugă
produsul chiar fără rând de inventar (`:423`). Asta înseamnă fulfillment 0, adică **−0.04/tick**. La
`p ≥ R`, cererea dispusă este 0, deci fulfillment-ul și termenul de preț sunt 0 (nimic vândut), iar
**rating-ul îngheață**. Timeline: cel mai devreme contract este trimis la tick 0, se activează la
tick 1 și livrează primul lot la tick 2 (manual, „Contract lifecycle”). Deci **toate magazinele sunt
goale la tick 1**. Log-ul de meci confirmă: `agent-match/logs/beta.md` arată 3.0 → 2.96 → 2.92.

Rezultate (p6 Q6a, duopol de 400 de clienți, rival scutit cu prima livrare la t=2):

| prima livrare | rating după ticurile goale (fără / cu scut) | NW T=50 (fără / cu scut) | NW T=200 |
|---|---|---|---|
| t=2 | 2.96 / 3.00 | 126,126 / 126,126 (rotunjire) | 512k / 512k |
| t=3 | 2.92 / 3.00 | 121,440 / 123,552 (**+1.7%**) | 503k / 510k |
| t=4 | 2.88 / 3.00 | 118,910 / 120,978 (+1.7%) | 498k / 507k |
| t=6 | 2.80 / 3.00 | 111,870 / 115,830 (**+3.5%**) | 485k / 502k |

O pauză de livrare de 2 tick-uri la mijlocul jocului: +0.08 rating, +1% NW (Q6d). Un magazin fără preț
setat pierde la fel (−0.04/tick, Q6b). Pentru un monopolist, efectul este irelevant (Q2). Generalizare:
`price = max(p_target, R(1 − S/M))`. Cu S=0 asta dă automat R. Este aceeași formulă cu price-to-stock
din Q1. Prețul se poate seta încă din AUCTION, imediat după ce câștigăm magazinul.

Etichetă: **SAFE** (manualul spune explicit că penalizarea se raportează la cererea *dispusă*).
Încredere: mare.

---

## Q7 — Magazine multi-zonă

- **Mai multă cerere pe același raft:** X (A:450 + B:350, raft 440) față de același magazin doar în A.
  Cu 1 rival în fiecare zonă, NW la T=50 este 258.5k față de 145.2k (×1.78). Cu 3+3 rivali: 128.7k
  față de 72.6k. Monopol pe ambele zone: 518k (p7 Q7a). Raftul limitează doar la monopol pe ambele
  zone pentru Badlands (preț 44).
- **Dilutare (SAFE, exploatabil):** ponderea termenului de preț are la numitor totalul unităților
  vândute de magazin în *toate* zonele, inclusiv zonele-monopol unde delta este 0 (`:530-531`). X
  disputat în A (rival@33), dar singur în B, la prețul 42: rating 3.06 (T=50) și 3.23 (T=200). Același
  magazin doar în A: 2.83 și 2.13 (p7 Q7b). Practic, latura de monopol „acoperă” penalizarea din
  latura disputată, deci un multi-zonă cu monopol într-o zonă poate ține prețul aproape de p\*.
- **Un singur preț pentru două piețe:** pierdere mică. Cu rival@33 în A și @48 în B, cel mai bun preț
  unic este 40 față de 42, o diferență de 0.4% la T=50 (Q7c). Stocul se împarte proporțional cu cererea
  dispusă, deci nu există stockout pe o singură zonă.
- „Strict mai bun”? Ca generator de cerere și ca robustețe a rating-ului, da. Singurul dezavantaj
  este prețul la licitație, care ține de alt agent.

Etichetă: **SAFE**. Încredere: mare.

---

## Q8 — Java comparat cu manualul (detalii care contează pentru bot)

Nu am găsit contradicții de fond. Detalii relevante (`SimulationEngine.java`):
1. **Rotunjire `Math.round` half-up** peste tot (`:394-398`, `:433`). `round()` din Python (banker's)
   greșește `maxDemand` pentru **25% din numerele de clienți** (147 × 1.5 = 220.5 → Java 221, Python 220;
   p8 Q8b). Pentru prognoză folosiți `floor(x + 0.5)`.
2. **Rating-ul folosit** atât pentru împărțirea clienților, cât și ca bază la re-rate este cel de la
   începutul tick-ului (`:390`, `:541`). Fulfillment-ul și prețul se adună, iar clamp-ul se aplică o
   singură dată la final, fără limită per termen.
3. **„Participating” = magazin deținut de o echipă din roster** (`:384-386`). Nu se cere stoc sau preț,
   deci magazinele moarte iau clienți (vezi Q2).
4. **Fără preț setat: preț 0, fraction = 1** (`:427-430`). Asemenea vânzări intră în medie (`:446`),
   dar nu aduc venit (`:450`). API-ul cere `price ≥ 1` (`PricingService.java:59`), deci odată setat,
   prețul nu mai poate reveni la 0.
5. **„≥2 magazine vând”** = ≥2 `Store` distincte cu `take > 0` pentru produs în zonă (`:552`). Cele două
   magazine proprii se numără. O vânzare de o singură unitate primește delta completă cu pondere
   u/total (p8 Q8d: 1 unitate @60, cu media 40.2 → termen de preț −0.025, plus −0.037 stockout = −0.063).
6. Delta de preț este nemărginită în jos (`:529`), iar numitorul ponderii include zonele fără delta (`:530`).
7. `R` se calculează din media *tuturor* furnizorilor din scope (`averagingDouble`, `:351-355`). Trebuie
   recitit la runtime dacă harta se schimbă.
8. Jocul se termină după shopping și re-rate (`:143-149`). Ultimul tick contează integral pentru venit.

---

## Ipoteze respinse

1. **„Optimul este R/2 ≈ 33.”** Fals pentru profit, deoarece optimul este (R+c)/2 ≈ 42–45. R/2 pierde
   14–32% la monopol (p2c). Pe harta întreagă la T≤50, const 42 e cu 8–32% peste const 33 (p9).
2. **„Raftul (220–440) limitează, deci prețul de golire.”** Fals la setările default: la p\*, cererea
   dispusă este 36% din maxim și nu depășește raftul în 0/29 cazuri (p1). Excepții: Badlands monopol
   pe ambele zone, sau dpc ≥ ~2.5–3.
3. **„Rating-ul poate ajunge de la 3.0 la 5.0 sau 0.5 în 50 de tick-uri prin preț.”** Realist ±0.3
   (p3b). Extremele cer preț ≈ 0 sau dumping.
4. **„Undercut devreme, ridici târziu aduce mult.”** La T≤100 câștigul este +0.1…+0.7% față de cel mai
   bun constant (p3c, p4b). Aduce mult doar la T≥200, și atunci practic se reduce la dumping.
5. **„Fire-sale în ultimele tick-uri.”** Fals: optimul rămâne ~42 indiferent de stoc (p4a).
6. **„Momeala scumpă ridică media zonei.”** Fals: −30…−41% (p5c).
7. **„Dumping-ul este profitabil în jocul de 50 de tick-uri.”** Fals: −0.1…−4%, break-even la tick
   87–117, cere ~92–113k cash (p5a/e/f).
8. **„Un preț unic pentru un magazin multi-zonă cu rivali diferiți e o problemă.”** Costul este <0.5%
   la T=50 (p7c).
9. **„Al doilea magazin propriu în zonă, ținut în pauză, nu strică.”** Fals: clienții lui se pierd
   (−50%, p5c).

---

## Politica de preț recomandată (pseudo-cod)

```text
INIT (din GET /suppliers, /game/state; setări de la organizatori):
  R       = k * mean(supplier.pricePerUnit)           # 65.571 default
  v       = min(supplier.pricePerUnit)                # 18, valoarea stocului în NW
  SHIELD  = ceil(R)                                   # 66 -> cerere dispusă 0
  jr(x)   = floor(x + 0.5)                            # Math.round Java
  imediat după ce câștigăm un magazin (încă în AUCTION): PUT price = SHIELD

LA FIECARE TICK t (după evenimentul tick t-1, înainte de procesarea tick-ului t):
  L = T - t                                           # tick-uri rămase după acesta
  for store s in my_stores:
    S  = stock(s) + livrări_garantate_în_t(s)         # contracte ACTIVE cu startTick < t <= endTick, cap la raft
    Mx = Σ_zone jr(1.5 * jr(pop_z * r_s / Σ r_owned_z))   # rating-uri publice din zone-stats
    c_m = (L == 0 or nu mai comandăm pentru s) ? v : costul unitar marginal al reaprovizionării
    p_static = round((R + c_m) / 2)                   # 42 la c=18, 44 la 21.86, 45 la 24

    if S == 0: price = SHIELD; continue               # scut: rating înghețat

    contested = există altă vânzare/alt magazin deținut în vreuna din zonele lui s
    if not contested or rating(s) >= maxRating - 1e-6:
        p_target = p_static                           # monopol sau plafon: rating-ul nu mai aduce nimic
    else:
        δ = min(12, round(L / 18 * (ratingDeltaScale / 0.05)))   # rampă automată spre p_static
        # (calibrat pe default; scalarea cu ratingDeltaScale e euristică, recalibrați cu p3e/p9)
        p_target = p_static - δ                       # T=50: ~39-40 la început, 42 la final
        avg_inf = p_prev / (1 - (Δr_prev - fulfil_prev) / ratingDeltaScale)   # inferență Q5d
        if avg_inf < 0.6 * p_prev and rating nu e la clamp:   # cineva face dumping (prag 0.6 = euristic;
                                                              # un dump real dă avg ~ 1/3 din preț, p5a)
            price = SHIELD; continue                  # îngheață rating-ul, atacatorul arde bani

    p_clear = cel mai mic p întreg cu jr(Mx * (1 - p/R)) <= S   # price-to-stock
    price   = clamp(max(p_target, p_clear), 1, SHIELD)
    PUT /stores/{s}/pricing doar dacă s-a schimbat

OPȚIONAL (GREY, numai dacă T - t >= 100, cash liber >= 120k, aprovizionare ~400/tick disponibilă,
rivali cu preț fix care NU se scutesc):
  dump: price = 1 cu stoc plin până când rating-ul rivalilor ≈ 0.5 (~15 tick-uri/1 rival, ~30/3 rivali),
  apoi politica de mai sus. Se oprește imediat dacă rivalul încetează să vândă (s-a scutit).
```

Validare pe harta default (`p9_fullmap.py`, 60 de extrageri aleatoare de proprietari, rivali cu preț
fix din {27, 33, 38, 42}; politica `smart2` de mai sus fără dumping):
- față de „const 33”: **+10…+17% (c=18)** și **+23…+33% (c=21.86)** la T=16/50;
- față de „const 42”: +0.3…+2.1% la T≤50 și **+0.6…+23% la T=200** (+6…+23% cu ≥8 echipe) (unde „const 42” pierde chiar față
  de 33, pentru că prețul fix e prea mare în războiul de rating lung).

## Note pentru ceilalți agenți
- **Licitație:** valoarea unei zone-monopol față de un duopol ≈ 145k la T=50 (Sandsong). Magazinele
  multi-zonă aduc ×1.8 cerere. Valoarea totală scalează liniar cu T (tabelul Q2a).
- **Aprovizionare:** la p≈42, cererea totală pe hartă este ≈ 0.36 × 4020 ≈ 1460 unități/tick, mult sub
  capacitatea de 5027. Costul marginal real pentru p\* se alege din ce furnizor câștigi. În ultimul
  tick, stocul cumpărat cu c>18 pierde c−18 pe unitate.
