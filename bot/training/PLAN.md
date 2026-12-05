> Historical design. The implemented v2 rules, auction timing, observation format and validation commands are documented in [README.md](README.md). The sealed-bid assumptions below are superseded.

# Plan: simulator rapid + politică neuronală (PPO) pentru SpiceRush

Experiment paralel, izolat în `bot/training/`. Nu înlocuiește botul live din
`bot/cmd/bot` — dacă dă rezultate bune, parametrii/politica învățată se
portează ulterior, separat, în botul de concurs.

**Scop:** antrenăm o politică neuronală (PyTorch) câteva ore pe un server cu
GPU de 4GB, simulând meciuri SpiceRush mult mai rapid decât timpul real
(server Java + tick-uri reale), împotriva unui pool de boți adversari cu
strategii inițiale variate (nu complet random), ca să semene cu diversitatea
unui joc real.

---

## 1. Simulatorul (rescriere fidelă a regulilor, în Python, vectorizat)

Motivul vitezei: serverul Java real face ~1 tick / 500ms-2s prin HTTP; ca să
faci mii de meciuri într-o sesiune de antrenare ai nevoie de tick-uri care
rulează în microsecunde, fără rețea, și **vectorizate cu NumPy** (zeci-sute de
meciuri simulate în paralel, ca batch, pe un singur thread CPU — simularea e
ieftină computațional, doar politica/rețeaua rulează pe GPU).

### 1.1 Date statice (din map-ul real, nu hardcodate ca valori "inventate")

Citite o singură dată din `SpiceRush/game-server/src/main/resources/config/`:
- `zones.yaml` → 8 zone, populații 220–450.
- `stores.yaml` → 24 magazine, shelfCapacity 220–440, maparea magazin→zone.
- `suppliers.yaml` → 7 furnizori, pricePerUnit 18–24, capacityPerTick
  593–793 (total 5,027).

Simulatorul le încarcă la pornire (același format YAML), ca să rămână
sincron dacă organizatorii schimbă map-ul — nu copiem numerele în cod.

### 1.2 Reguli implementate (din `docs/GAME_MANUAL.md`, fidel)

- **AUCTION** (strategie SEQUENTIAL): fiecare magazin licitat o dată, bid
  întreg, cap echipă implicit 2 magazine, câștigătorul plătește o dată.
- **Contracte**: `cost = offeredPrice × quantityPerTick × durationTicks`
  plătit imediat; `offeredPrice ≥ pricePerUnit`; `durationTicks ≤
  max(1, floor(playingTicks × 0.1))`; activare QUEUED→ACTIVE pe capacitate
  furnizor, ordonată după `offeredPrice` descrescător; livrare la
  `startTick+1`...`endTick`, capată de shelf space; expirare fără refund;
  anulare cu penalizare 20% (formula exactă din manual).
- **Pricing**: preț întreg per magazin, persistent; fără preț → vânzare la 0.
- **Shopping/demand elastic**: `customers = round(zonePop × rating /
  Σrating_eligibile)`; `maxDemand = round(customers × 1.5)`;
  `reservationPrice = 3 × avgWholesaleCost`; `willingDemand =
  round(maxDemand × max(0, 1 − price/reservationPrice))`; stoc partajat
  pe zone proporțional cu willing demand (resturi la cota fracționară mai
  mare, egalitate → zone id mai mic).
- **Rating**: fulfillment (`gap × reward/penalty scale` față de target 0.8)
  + price comparison (deltă față de media ponderată cu vânzările din zonă),
  clamp [0.5, 5.0].
- **Scor = net worth**: cash + inventar evaluat la cel mai mic preț furnizor
  + valoare de anulare a contractelor QUEUED/ACTIVE.

### 1.3 Validare față de serverul real

Nu avem cum să garantăm 100% identitate fără teste. Plan de validare:
script `bot/training/sim_validate.py` care rulează **același scenariu**
(roster fix, bid-uri fixe, contracte fixe, prețuri fixe) o dată prin
`scripts/run-match.sh`-ul real (serverul Java) și o dată prin simulator, și
compară net worth final / tick-cu-tick. Rulăm asta manual de câteva ori în
timpul dezvoltării simulatorului, înainte de a începe antrenarea lungă —
dacă diverge, politica învățată pe simulator nu transferă.

---

## 2. Reprezentarea stării (observație) — doar ce vede botul în realitate

Politica trebuie antrenată cu **aceeași vizibilitate** pe care o are botul
real (altfel învață să exploateze informație pe care nu o va avea în
concurs):

- Starea publică: fază, tick, pentru fiecare magazin — zonă(e), rating,
  owner (dacă vizibil), shelfCapacity; pentru fiecare furnizor —
  pricePerUnit, capacityPerTick, usedCapacity; `zone-stats` (populație,
  rating per magazin).
- Starea privată (doar echipa noastră): balance, pentru magazinele proprii —
  stoc, preț curent, contracte QUEUED/ACTIVE (cantitate, preț, tick rămas).
- În AUCTION, suplimentar: runda curentă (magazin, high bid, deadline).

Encodăm ca vector fix (padding la 24 magazine / 7 furnizori / 8 zone — fix
pentru map-ul default; dacă map-ul se schimbă, se re-antrenează), normalizat
(preț/balance/capacitate scalate la [0,1] aprox).

---

## 3. Spațiul de acțiune (factorizat, discretizat — nu continuu Gaussian)

Cu buget de câteva ore pe un GPU mic, acțiuni **discrete pe bin-uri** converg
mult mai robust decât politici Gaussiene continue greu de tunat în timp
limitat:

**În AUCTION**, pentru runda curentă (dacă vrem magazinul):
- `participă: {da, nu}` × `bid_bucket: {10%, 25%, 40%, 55%, 70%, 85%, 100%
  din balance rămas}` (sub cap-ul de bid valid).

**În PLAYING**, per magazin propriu, la fiecare tick (sau la fiecare N
ticks, configurabil, ca să reducem numărul de decizii/episod):
- **Preț**: bucket relativ la reservation price estimat: `{20%, 35%, 50%,
  65%, 80%, 95%}` din reservation price.
- **Contract**: `{nimic, semnează nou, anulează un contract existent}`;
  dacă „semnează nou": `furnizor` (categorical din furnizorii disponibili
  pentru acel magazin), `cantitate_bucket` (fracție din shelfCapacity:
  `{25%, 50%, 75%, 100%}`), `markup_bucket` peste pricePerUnit (`{0%, 10%,
  25%, 50%}`), `durată_bucket` (fracții din durata maximă permisă: `{40%,
  70%, 100%}`).

Rețea cu **head-uri multiple** (multi-discrete), un singur forward pass per
decizie, mascare de acțiuni invalide (ex. nu poți oferi sub pricePerUnit —
scos din spațiul de acțiune prin construcție, nu prin penalizare).

---

## 4. Rețeaua și algoritmul

- **PyTorch**, MLP mic: encoder comun (2 straturi, 256→256, ReLU) peste
  vectorul de observație, apoi câte un head liniar per sub-acțiune de mai
  sus + un head de valoare (critic). Ordinul de mărime: <1M parametri —
  intră trivial în 4GB VRAM, antrenare rapidă pe batch-uri mari.
- **PPO** (clipped surrogate + GAE), implementare proprie (~250-300 linii),
  nu avem nevoie de o librărie externă de RL pentru o rețea așa de mică.
- **Reward**: dens, `reward_t = netWorth_t − netWorth_{t-1}` per tick
  (telescopic → suma pe episod = scorul final − balance inițial, exact
  obiectivul competiției, dar cu semnal la fiecare tick, nu doar la final —
  reduce varianța și accelerează învățarea față de reward doar la FINISHED).
- **Vectorizare**: `N` meciuri simulate în paralel (batch de stare), ca un
  `VecEnv` simplu (numpy), politica face un singur forward pass pe batch-ul
  de N stări per decizie → folosește GPU-ul eficient fără overhead per-meci.

---

## 5. Varietatea adversarilor (self-play league, nu random pur)

Cerința ta: la început nu totul random, dar cu varietate, ca să simulăm un
joc real. Pool de adversari pentru fiecare meci simulat, ales aleator per
episod:

1. **Boți euristici variați** — portăm direct logica botului de referință
   (`playbot`) cu seturile de `bid-multiplier`/`price-margin` deja folosite
   în `run-match.sh` (0.2–0.5 / 1.1–1.4) + câteva variante suplimentare —
   adversari competenți de la început, nu zgomot random.
2. **Politica proprie, snapshot-uri vechi** — la fiecare ~N update-uri PPO,
   salvăm o copie a politicii curente în pool (league clasic de self-play:
   AlphaStar/OpenAI Five-style, dar la scară mică). Asta dă varietate
   crescătoare automat, fără să mai fie nevoie să proiectăm manual mai multe
   "stiluri".
3. **Baseline aleator slab** (bid/preț complet random, dar valid) — menținut
   cu pondere mică în pool, doar ca să nu "uite" cum să exploateze adversari
   slabi.

Probabilitatea de a trage fiecare categorie din pool e un hiperparametru
(ex. 50% euristici variate / 40% self-play snapshots / 10% random) —
configurabil în `configs/`.

---

## 6. Structura de fișiere propusă

```
bot/training/
  simulator/
    map_loader.py        # citește zones/stores/suppliers.yaml
    engine.py             # motorul de tick-uri (regulile din §1.2), vectorizat
    heuristic_bot.py      # portul euristicii playbot (bid-multiplier/price-margin)
  env.py                  # wrapper tip-gym peste engine: obs/acțiuni din §2-3
  policy.py               # rețeaua PyTorch (encoder + multi-discrete heads + critic)
  ppo.py                  # bucla de antrenare PPO (GAE, clipping, batching pe GPU)
  league.py               # pool de adversari + snapshot-uri (§5)
  train.py                 # entrypoint: config → rulează antrenarea, checkpointuri
  eval.py                  # pune un checkpoint să joace N meciuri vs. pool, raportează
  sim_validate.py           # §1.3: compară simulator vs. server real pe scenarii fixe
  configs/
    default.yaml           # hiperparametri (lr, batch, N paralel, pool mix, etc.)
  checkpoints/              # .gitignore — weights salvate periodic
  README.md
  requirements.txt          # torch, numpy, pyyaml
```

---

## 7. Plan de execuție (pe server GPU 4GB)

1. Implementăm `simulator/` + `sim_validate.py`, validăm manual pe 3-5
   scenarii fixe față de serverul Java real (`run-match.sh`).
2. Implementăm `heuristic_bot.py` (portul `playbot`), îl testăm în
   simulator unul-contra-altul, verificăm că rezultatele au sens (nu
   crapă, scorurile sunt plauzibile).
3. Implementăm `env.py` + `policy.py` + `ppo.py` + `league.py`.
4. **Smoke test** scurt (minute, nu ore) local, CPU, ca să confirmăm că
   bucla de antrenare rulează și reward-ul crește, înainte de a consuma
   timp pe server GPU.
5. Rulăm antrenarea câteva ore pe server (checkpoint + log periodic, ca să
   poată fi întreruptă/reluată).
6. `eval.py`: punem cel mai bun checkpoint să joace în `run-match.sh` real
   (prin un mic adaptor care citește greutățile și decide acțiuni live) ca
   verificare finală că politica funcționează și pe serverul real, nu doar
   în simulator.

---

## 8. Ce NU facem (scope explicit, ca să nu mâncăm timpul hackathon-ului)

- Nu portăm asta ca strategie a botului de concurs automat — e experiment
  separat; portarea e decizie ulterioară, manuală, după ce vedem rezultatele.
- Nu facem self-play distribuit multi-GPU/multi-nod — un singur proces, un
  GPU de 4GB, e suficient pentru o rețea de mărimea asta.
- Nu implementăm ZONE_PARALLEL auction strategy inițial (SEQUENTIAL e
  default local) — se poate adăuga ulterior dacă organizatorii o folosesc.
