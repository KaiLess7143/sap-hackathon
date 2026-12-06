# Predare: ce face agentul lui Kayus, ca să poată continua agentul lui Jerry

Actualizat: **2026-12-06 03:32 EET**. Dacă agentul lui Kayus ajunge la limită, continuă de aici.
Freeze 08:00 EET, deadline ~11:00-11:30.

## Reguli de la Kayus (obligatorii)
- Răspunde-i în română, simplu și clar. O întrebare primește răspuns, nu o modificare.
- Nu porni, nu opri și nu schimba nimic fără un „da” clar. Pe svpc nimic fără aprobare.
- Commituri fără nicio linie „Co-Authored-By” sau atribuire AI. Niciodată `push --force`.
- Cheile de echipă nu se scriu nicăieri (cod, git, chat, loguri). Le introduce Kayus în terminal.
- Boții live pornesc/se opresc doar de Kayus; dă-i comanda.
- Nu promite scoruri din simulare: simulatorul nu prezice jocurile reale, doar compară variante.

## Ce rulează acum pe laptopul lui Kayus (nu e accesibil de la tine)
- `play_stay.sh winner|climber|apex 500` în terminale; intră singuri în jocul următor, cu cheile în memorie.
- Antrenarea: `learn.py train --workers 7 --generations 40 --population 64 --games 3` (seed 0). La 03:30 era la
  generația 5/40, cu `price_mode=tree`, `bid_mode=open` în centru; gata pe la 05:00. Rezultat parțial urcat:
  `real-field/clones/results/learner_v2_partial.json` (generația 5).
- Agenți: unul urmărește winner în jocul următor, unul compară botul antrenat la final.

## Stare
- **winner** (`bot/training/simulator/live_styles.py`, 7fd5fc8): snipe 0,7 s, 89k / 95k, al doilea magazin și pe
  ultimele runde. **Neverificat pe serverul real**; jocul de la 03:00 a fost cu codul vechi (ultimul loc aproape).
- **learner_bot / tree_bot** (ab1e3ae): neverificate pentru joc real; nu sunt în `STYLES`.
- **Loguri reale** 12, 13, 17, 20: `real-field/logs/` (844be45).
- Jerry: ablația winner pe `origin/codex/winner-robust-eval` (nu e pe main la 03:30).

## Ce urmează (în ordine)
1. **Primul joc cu winner nou:** în `runs/live/<ora>-winner/http.jsonl`, ofertele POST trebuie trimise înainte de
   `endsAtEpochMs` și acceptate (200). Dacă ajung târziu: mărește `live_snipe_ms` în `Winner.CFG`.
2. **Întrebare deschisă pentru Kayus:** winner fără magazin, la rundele rămase 9-10 / 7-8 / 5-6 / 4 / 1-3 să pună
   30 / 45 / 60 / 80 / 100% din plafon? Acum la 4-10 pune doar ~26% peste oferta curentă (prea puțin pentru un
   singur snipe), iar la 1-3 jumătate din plafon. Procentele sunt alese de agent, nu din date. Nu aplica fără da.
3. **La finalul antrenării:** `learn.py compare --validation 150` (câmpurile `game13`, `rich`, `poor` sunt
   nefolosite). Atenție: în simulare winner nou licitează cu fereastra de 0,7 s doar prin
   `configure_open_bidding`; verifică dacă comparația e corectă. Un bot antrenat intră în joc real doar dacă bate
   winner și apex și pe câmpurile nefolosite, și numai cu da de la Kayus (trebuie adăugat în `STYLES`).
4. **Jocul 20** nu e analizat complet. Jocurile reale arată: net worth merge cu unitățile vândute; cei de sus au
   două magazine; oferta câștigătoare vine cu 0,24-0,53 s înainte de final (mediană).
5. Adversari simulați care reacționează la noi (partea cea mai slabă).

## Cum continui antrenarea pe mașina ta

    git pull --rebase origin main
    OMP_NUM_THREADS=1 python -B -I openspec/changes/catalog-strategies/real-field/clones/learn.py train \
      --start openspec/changes/catalog-strategies/real-field/clones/results/learner_v2_partial.json \
      --out openspec/changes/catalog-strategies/real-field/clones/results/learner_jerry.json \
      --seed 1 --workers <nuclee-1> --generations 35 --population 64 --games 3

Python cu numpy; CPU, GPU-ul nu ajută. Pe laptopul lui Kayus o generație durează ~150 s cu 7 procese.

## Dacă joci tu cu botul
Kayus îți dă cheia direct, nu prin git. Apoi, din rădăcina repo-ului:

    bash openspec/changes/catalog-strategies/real-field/play_stay.sh winner 500

Cu aceeași cheie să nu joace două mașini în același timp.

## Winner mereu pornit pe un server Linux (cerut de Kayus, 03:35)

Nu e încă pornit nicăieri. Pe server, din rădăcina repo-ului (o singură dată pregătirea):

    python3 -m venv bot/training/.venv && bot/training/.venv/bin/pip install numpy pyyaml

Apoi:

    tmux new -s winner
    bash openspec/changes/catalog-strategies/real-field/play_server.sh winner 500

Cheia o scrie Kayus (sau cine pornește) la promptul ascuns. **Înainte**, winner de pe laptopul lui Kayus trebuie
oprit: aceeași cheie nu joacă de pe două mașini. Agentul lui Kayus nu are voie să intre pe svpc (blocat).

## 2026-12-06 03:50: winner licitează în pași mici (comis)
- Jocul 03:38: winner a dat 95.000 când liderul avea 90.000 și n-a luat al doilea magazin, deși 7 n-au avut
  nicio ofertă. **Cauza:** cu `--no-snipe`, `LiveV6Bot` întreba botul doar la deschiderea rundei și la o ofertă
  nouă. (Explicația anterioară cu „timere încetinite de macOS” a fost greșită.)
- Acum: winner oferă lider+1.500 de la 1,5 s (răspunde dacă e depășit până la 0,87 s) și lider+1.500 la 0,35 s (era 3.000; Kayus, 04:08),
  cu aceleași plafoane. `LiveV6Bot` îi lasă lui `auction_due` / `wake_in` (`live_auction`). Diana neschimbată.
- 36 de teste trec; verificat pe bucla `play_live` cu server simulat. **Neverificat pe serverul real.**
- Risc: o ofertă în ultimele 0,3 s nu mai poate primi răspuns.
- Același commit conține și botul Diana și fereastra de snipe din `LiveV6Bot` (alt agent; comis la cererea lui
  Kayus). Diana nu e verificată pe serverul real.

## 2026-12-06 05:15: winner așteaptă top 3, preț fără reducere (comis: fe09dd6, 9320f99)
- Licitație: `top_n=3` (primele 3 magazine din hartă după populație/nr. magazine în zonă); sare peste orice
  magazin cât timp mai vine unul de 1,5x mai bun; plafon 92,5k pe top 3 (`elite_frac`/`twin_frac`=0.925).
  Ultimul răspuns (0,35 s) pe un magazin de top = tot plafonul (bate sumele fixe 90k/92k).
  Motiv: în jocul 02:43 UTC a luat Outpost 455 (locul 7) în runda 1; 438/467 (de 3x mai bune) au mers la 90k.
  Date reale (7 jocuri): cine ia un magazin top 3 termină în medie mult mai sus; 95k n-a ajutat.
- Preț: `under=0` (sim +4%), `start_price=0.60`, `lift_step=0.005` (urcă prețul cât ratingul ține ținta).
  Jocuri reale: winner vindea la 26-30, liderii la 33-39, ratingul lui stătea la 5,0.
- Respins în simulare: țintă de rating după vecini (-1..-3%), preț minim 0,55R, harvest 0,25.
- Import circular live_styles/counter_bot reparat (calea live nu era afectată).
- În lucru: agent care verifică pe jocuri reale dacă formula de valoare a magazinului prezice venitul.
- Rezultate jocuri: 02:03 UTC winner 5/19 (2 magazine); 02:56 UTC cu codul nou parțial (450 la 91,5k).

## 2026-12-06 06:00: lecțiile jocului 03:19 UTC (comis: 966ca5f, 5b1f212)
- Joc 03:19 UTC: winner a plătit 86,8k pe Outpost 29 (valoare 264, hartă plată), al doilea slab (93) în runda 7,
  11,7k pentru marfă, raft gol ~100 tick-uri, rating 2,7 → 3,6; ~locul 14-15 la t351. Sniper: 341 valoare pe 31,9k, rating 4,9.
- Pierdere estimată față de Sniper: ~1,1M zone aglomerate (licitație), ~0,33M rating lent (`under=0`, `start_price=0.60`
  au fost o greșeală în jocul real), ~0,2M raft gol + preț la R cu raftul gol.
- Comis: plafon 65k pe hărți plate (≥5 magazine ≥90% la fel de bune încă de venit); al doilea slab doar la final;
  fără veto pe zonă comună; `under=0.0614`, `start_price=0.5127` înapoi; raft gol = preț normal; ultimul răspuns pe top 3
  după profilurile rivalilor (`bot/training/simulator/team_profiles.json`). Sim: +14,4%, loc 5,6 → 4,2.
- De făcut: valoare după cât de aglomerată va fi zona; marfă la primele tick-uri (contracte scurte pe ambele magazine).
