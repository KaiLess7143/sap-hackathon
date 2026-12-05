# Critic A — Licitație și valoarea magazinelor (rebuttal la doc 01 și doc 05)

Rol: critic adversarial pe `01-auction-and-store-valuation.md` (țintă principală) și
`05-opponents-and-tournament.md` (țintă secundară). Toate cifrele de mai jos sunt produse de scripturile mele
din `research/strategy/scripts/debate/critic-A/` (output brut în `out/*.md`), pe simulatorul validat
`sim-ref` (read-only) și pe harness-ul din doc 05 (importat, nemodificat).

```sh
cd "/Users/vic/Documents/hackathon sap/sap-hackathon/research/strategy/scripts/debate/critic-A"
source "/Users/vic/Documents/hackathon sap/sap-hackathon/bot/training/.venv/bin/activate"
export PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref:$PWD:$PWD/../.."
python value_decomp.py          # conflict 1: aceeași alocare jucată de operatorul doc 01 și de cel din doc 05
python corrected_table.py       # conflict 1: tabelul corectat de valori
python tourney_ext.py probe     # conflict 2: monopoly vs monopoly+anti-DNQ vs adaptive (9 config, 80 jocuri, seed-uri doc 05)
python tourney_ext.py audit     # conflict 3a: "richest+1" vs prețul real de închidere, pe runde
python tourney_ext.py deviate   # conflict 3b: lume all-patient cu deviatori (8/12/16 echipe)
python tourney_ext.py snipe     # conflict 3d: sweep offset de snipe în harness
python tourney_ext.py n20 200; python tourney_ext.py n20b 200; python tourney_ext.py n20c 400
python tourney_ext.py n20dev 100; python tourney_ext.py hyb 400   # regimul real: ~20 echipe, DNQ ca constrângere
```

Fapt nou primit de la critic C (verificat în manual, linia 131): competiția reală are **~20 de echipe, 3 runde
cu scorurile însumate**, iar clasamentul combinat sortează întâi după **cea mai proastă clasificare din toate
rundele** (unclassified → DNQ → DNS → DSQ). Un singur DNQ într-o rundă = sub toate echipele clasificate.
La 20 de echipe sunt 40 de sloturi pe 24 de magazine ⇒ **raritate**. Am evaluat recomandarea finală la 20 de
echipe, cu P(DNQ)/rundă tratat ca o constrângere aproape strictă (țintă < 0,5%).

---

## Conflictul 1 — Cât valorează un magazin?

**Claim A (doc 01):** un magazin aduce 114k–400k în 50 de tick-uri dacă e singur în zonele lui, 56k–204k dacă
le împarte cu 1 rival.
**Claim B (doc 05):** profitul brut per magazin e ~35–40k când toate cele 24 sunt deținute, 55–75k la 8 echipe,
până la ~120k contra rivalilor naivi.

**Testul meu** (`value_decomp.py`): aceleași alocări forțate (fără licitație) sunt jucate în motor de **ambii**
operatori: doc 01 (`auction/common.Operator`) și doc 05 (`tournament/common.Operator`). Așa izolez fiecare ipoteză.

| magazin (pop) | doc 01 op, singur în joc | doc 05 op, singur | doc 01 op, monopol + 7 echipe în alte zone | doc 05 op, idem |
|---|---|---|---|---|
| Ginger (450) | 231.680 | 218.449 | 205.130 | 171.961 |
| Juniper (290) | 149.190 | 140.228 | 131.618 | 114.088 |
| Duneshade (220) | 113.753 | 107.263 | 101.386 | 86.955 |
| Malachite (800) | 400.372 | 383.127 | 364.822 | 282.312 |

| scenariu (12 alocări aleatoare) | operator | medie / magazin deținut | pe n_z (magazine deținute în zona lui): medie | profit / unitate de pop. efectivă | pool total |
|---|---|---|---|---|---|
| 8 echipe × 1 (8 deținute) | doc 01 | 122.279 | n=1: 170k; n=2: 100k; n=3: 94k | 454 | 978k |
| 8 echipe × 1 | doc 05 | 109.333 | n=1: 153k; n=2: 89k; n=3: 84k | 409 | 875k |
| 8 echipe × 2 (16 deținute) | doc 01 | 71.978 | n=1: 143k; n=2: 80k; n=3: 65k; n=4: 62k | 438 | 1,15M |
| 8 echipe × 2 | doc 05 | 61.067 | n=1: 118k; n=2: 68k; n=3: 55k; n=4: 53k | 374 | 977k |
| 12 echipe × 2 (toate 24) | doc 01 | 48.865 | n=3: 43k; n=4: 51k | 437 | 1,17M |
| 12 echipe × 2 | doc 05 | 41.118 | n=3: 36k; n=4: 43k | 368 | 987k |

**Descompunerea diferenței de 3–5×** (ordonată după mărime):

1. **Împărțirea zonei (×1/n_z), factorul dominant (÷2 … ÷4).** Doc 01 pune în TL;DR valoarea de *monopol*. Doc 05
   raportează *media* într-un teren unde 16–24 din 24 de magazine sunt deținute. Pool-ul total e fix
   (~1,15M cu operatorul bun) și se împarte la numărul de magazine deținute: 1,15M/16 ≈ 72k, 1,17M/24 ≈ 49k.
   Nu e o contradicție, e o comparație între mere și pere.
2. **Concurența pe capacitatea furnizorilor: −9…−15%.** În `store_values.py` operatorul doc 01 e **singur în
   motor** și primește tot Sandfire@18. Cu 7 echipe care operează în alte zone: Ginger 231,7k → 205,1k (−11%),
   Duneshade −11%, Malachite −9%. Profitul pe unitate de populație efectivă scade de la 515 la ~437. Pool-ul
   "1,39M" din doc 01 §1 e supraestimat cu ~17% (realizat: 1,15–1,17M).
3. **Eficiența operatorului din doc 05: −12…−16% față de doc 01** (headroom de 25% pe furnizori, undercut −3 în
   zonele disputate, buffer 1,08, anulare QUEUED). Cu 7 rivali, Malachite pierde −23% (282k vs 365k).
   Operatorul doc 05 are mai multă nevoie de furnizori decât găsește.
4. **D−1 livrări și lag-ul de activare: 0 diferență între documente.** Ambele rulează motorul validat. Doc 01
   include deja `c_eff = c·D/(D−1) = 22,5`. Ambii operatori semnează la tick 0 ⇒ prima vânzare e la tick 2.
   Un bot real care semnează abia la primul eveniment `tick` pierde încă un tick (doc 04 T2): −2%.
5. **Rating-ul:** cu operatori identici e neutru. Un rival "mort" (playbot) ia totuși ~40% din clienți la T=50
   (doc 01 §4, mecanism confirmat în `SimulationEngine.updateRatings`: termenul de preț se calculează doar din
   vânzări, iar stockout-ul scade doar 0,04/tick).

**Reproducerea cifrelor:**
- Doc 01: toate valorile de monopol se reproduc exact (231.680, 149.190, 113.753, 400.372).
- Doc 05: "55–75k la 8 echipe" se reproduce (61–72k). "~120k vs naivi" se reproduce (8 deținute: 109–122k).
  "35–40k cu toate 24 deținute" se reproduce aproximativ (41–49k; diferența vine din operatorii mai slabi din
  terenul lor, de ex. LLM la 0,6·R). Tabelul §3.1 din doc 05 **nu e produs de niciun script** din
  `tournament/` (nici `run_tournament.py` nu calculează profit/magazin), deci nu poate fi re-rulat direct. Ordinul
  de mărime îl confirm independent.

**Verdict: ambele au dreptate în ipotezele lor; doc 05 e cel realist pentru jocul cu 8 echipe.** Totuși
TL;DR-ul doc 01 ("un magazin valorează 114–400k") e **înșelător** ca valoare de planificare. Monopolul e un
caz ex-post. La ~20 de echipe (competiția reală) toate cele 24 de magazine se vând și **nu există monopoluri**.

**Tabel corectat** (`corrected_table.py`): `V ≈ κ · Σ_z P_z · E[1/n_z]`, cu κ ≈ 437 pentru operatorul bun în
prezența concurenței (370 pentru operatorul doc 05; 515 doar idealizat, singur în joc). T=50.

| magazin | zone (pop/nr. magazine) | monopol cert | toate magazinele vândute (**~20 echipe**) | E[V] la 8 echipe, proprietari aleatori | doc 01 "Monopol T50" |
|---|---|---|---|---|---|
| Malachite | Sandsong 450/4 + Flint 350/4 | 350k | **87k** | 130k | 400k |
| Badlands | Sandgrouse 400/4 + Sunflare 390/4 | 345k | **86k** | 129k | 395k |
| Addax / Aloe Water / Creosote | 290/3 + Aloe 220/4 | 223k | **66k** | 97k | 263k |
| Ginger / Gazelle Supply / Sandfire | Sandsong 450/4 | 197k | **49k** | 73k | 232k |
| Sunstone / White Cliff / Mirage | Sandgrouse 400/4 | 175k | **44k** | 65k | 206k |
| Basalt / Mesquite / Mesa | Sunflare 390/4 | 170k | **43k** | 63k | 201k |
| Juniper, Gazelle Water, Goldsand, Sandgrouse Caravan, Ashfall, Gazelle Trading | 290/3 | 127k | **42k** | 62k | 149k |
| Dustveil / Cinder / Heat Haze | Flint 350/4 | 153k | **38k** | 57k | 181k |
| Duneshade | Aloe 220/4 | 96k | **24k** | 36k | 114k |

Pentru operatorul din doc 05 se înmulțește cu 0,85. Consecință practică la 20 de echipe: un magazin valorează
**24–87k (median ~44k)**. Un preț de 40–50k pentru *primul* magazin e aproximativ neutru ca valoare și e
singura asigurare contra DNQ. Plafonul doc 01 de "~80k fără pierdere operațională" rămâne corect ca limită de
capital de lucru, dar la 20 de echipe e peste valoarea majorității magazinelor.

Încredere: **mare** (aceeași alocare, același motor, ambii operatori).

---

## Conflictul 2 — Monopol mic vs zonă mare împărțită

**Claim A (doc 01, 02):** monopolul e preferabil (robust la războiul de preț); 290 în monopol > 450/2.
**Claim B (doc 05):** strategia `monopoly` iese a 7-a în tournament (100% DNQ la sharks-24), dar prima în
free-for-all.

**Testul meu** (`tourney_ext.py probe`, aceleași seed-uri ca doc 05, 80 de jocuri pe configurație). Strategii noi:
- `mono_safe`: `monopoly` din doc 05, **literal**, plus **doar** regula anti-DNQ din `adaptive` și plafonul
  `richest+1`;
- `mono_snipe`: `adaptive_snipe` plus preferință explicită de monopol (plătește până la 0,75·V pentru un magazin
  ai cărui colegi de zonă sunt deja închiși nevânduți).

| config | adaptive_snipe rank / DNQ | monopoly rank / DNQ | **mono_safe** rank / DNQ | mono_snipe | magazine-monopol / joc (adaptive_snipe) |
|---|---|---|---|---|---|
| naive_heavy-8 | 1.21 / 0% | 1.31 / 0% | 1.32 / 0% | = adaptive_snipe | 0.99 |
| mixed-8 | 1.82 / 0% | 1.77 / 0% | 1.81 / 0% | = | 0.35 |
| sharks-8 | 3.50 / 0% | **2.83** / 0% | **2.74** / 0% | = | 0.12 |
| mixed-16 | 1.19 / 0% | 1.38 / 0% | 2.25 / 0% | = | 0.00 |
| sharks-16 | 2.39 / 0% | 12.10 / **79%** | 9.32 / **0%** (1,19 magazine) | = | 0.00 |
| mixed-24 | 2.54 / 2% | 1.26 / 0% | 2.55 / 0% | = | 0.00 |
| sharks-24 | 8.79 / 0% | 19.21 / **100%** | **8.36** / **0%** | = | 0.00 |
| 20 echipe (sharks / mixed / naive, 200 jocuri) | 3.78 / 4%; 1.26; 1.34 | 16.91 / **100%**; 1.32; 1.39 | 9.26 / 0%; 2.65; 1.66 | – | 0.00 |

Cifrele doc 05 pentru `adaptive_snipe` și `monopoly` se reproduc **exact** (aceleași seed-uri).

**Verdict: problema e implementarea, nu ideea. Dar și ideea are valoare marginală mică.**
- DNQ-ul vine din cod. Fără regula de securizare, `monopoly` pune bid-uri simbolice de 300 pe magazinele
  disputate și are `late_cap = 4000`. În raritate, `expected_rivals ≥ 2` mereu ⇒ nu licitează serios niciodată.
  Doar adăugarea regulii anti-DNQ (`mono_safe`) aduce **DNQ de la 100% la 0%** la sharks-24 (rank 19,2 → 8,4,
  cel mai bun din tabel). Partea slabă rămasă: bid-urile simbolice îl lasă cu 1,19 magazine la sharks-16.
- **La ≥12 echipe active nu există monopoluri.** Toate magazinele se vând, deci magazine-monopol/joc = 0,00
  în toate configurațiile cu 16/20/24 de echipe. La ~20 de echipe (cazul real), ideea de monopol e **nulă**.
- **La 8 echipe**, preferința explicită de monopol (`mono_snipe`) dă rezultate identice bit cu bit cu
  `adaptive_snipe`. Valoarea marginală (`Valuer`, K_z = 0 pentru colegii de zonă închiși nevânduți) prețuiește
  deja corect un monopol cert, iar prețurile din surplus sunt mici. O preferință separată nu schimbă nicio decizie.
- **Ex-ante, o zonă mică NU e mai bună.** Chiar tabelul doc 01: E[pop efectivă] la N=8 e 141 pentru o zonă de 290
  cu 3 magazine, 167 pentru un magazin single din Sandsong și 297 pentru Malachite/Badlands. "Monopolul" e o
  oportunitate de informație: un magazin ai cărui colegi de zonă s-au închis deja nevânduți (ordinea e
  aleatoare). Cât timp un coleg de zonă e încă de licitat, oricine are un slot liber îl poate lua cu ~1–3k în
  rundele târzii (audit: mediana prețului în rundele 9+ e 1–2,5k). Monopolul e fragil până la închiderea
  ultimului coleg. Un playbot mort în zonă înseamnă că nu e monopol: ia ~40% din clienți.

**Regula definitivă (când țintim zona mică vs zona mare):**

`V_i = κ · Σ_z P_z · E[1/(1+K_z)]`, cu `K_z` = rivali care dețin deja magazine în z + `q` × (colegi de zonă
încă nelicitați). Colegii închiși nevânduți contează 0. `q = min(1, sloturi_rivali_activi / runde_rămase)`.
Se alege magazinul cu `V_i − preț_așteptat` maxim. Pe regimuri:

| regim | ce înseamnă | țintă |
|---|---|---|
| N_activ ≥ 12 (2N ≥ 24; **competiția reală ~20**) | toate magazinele se vând, q = 1, zero monopoluri | multi-zonă (Malachite/Badlands 86k > Addax/Aloe Water/Creosote 66k) > Sandsong 49k > Sandgrouse/Sunflare 43–44k ≈ zone 290/3 42k > Flint 38k ≫ Duneshade 24k. Monopolul e irelevant. |
| 7 ≤ N_activ ≤ 11, rivali competenți | ~4–10 nevândute; q ≈ 0,7–1 la început | multi-zonă; un magazin dintr-o zonă mică devine țintă de top (plătește până la ~0,6·127k) **doar** când colegii lui sunt deja închiși nevânduți |
| N_activ ≤ 6 sau teren naiv (mulți DNQ / playbots) | q mic, monopolurile sunt frecvente (0,99/joc la naive-8) | `P_mic > P_mare / E[n_mare]`: un monopol 290 (127k) bate Sandsong împărțit cu 1 (98k); un monopol 220 (96k) ≈ Sandsong/2 |
| jocuri lungi (T ≥ 200) sau rivali care subcotează | termenul de preț din rating contează (doc 01: −32% la T=200) | crește ponderea monopolului cert (imun) cu ~+30% |

Încredere: **mare** pentru "implementare, nu idee" și pentru "zero monopoluri la ≥12 echipe"; **medie** pentru
pragurile de regim (depind de q, adică de cât de activi sunt rivalii).

---

## Conflictul 3 — Politica de licitare

### 3a. "Bid = balanța celui mai bogat rival eligibil + 1 = câștig sigur"

Claim (doc 01 §6.3 S4, doc 05 E3): cu balanțele publice în `/leaderboard`, `richest+1` câștigă sigur. Doc 01
adaugă: "după runda ~8 la N=8, rivalii activi au de regulă ≤ 20–30k".

**Testul meu** (`tourney_ext.py audit`, 120 de jocuri/teren; balanțele reconstituite rundă cu rundă; eligibil =
orice rival cu < 2 magazine):

| teren | runde | P(vândut) | preț median | media richest+1 |
|---|---|---|---|---|
| mixed-8 | 1–4 / 5–8 / 9–12 / 13+ | 1,00 / 1,00 / 0,71 / ≤0,04 | 35,1k / 12,2k / 1,0k / – | **100.001 în toate** |
| sharks-8 | 1–4 / 5–8 / 9–12 / 13–16 / 17+ | 1 / 1 / 1 / 0,99 / 0,01 | 33k / 3,4k / 2,5k / 76 | 100k / 100k / 100k / 55,8k / 312 |
| mixed-16, sharks-16 | toate | ~1 | 40k → 1k | **100.001 în toate** |

- **Mecanismul e corect.** În SEQUENTIAL balanța e plafonul real, deci un bid peste ea e garantat câștigător.
- **Ca BID e irațional.** Aproape mereu există un rival cu slot liber care n-a cheltuit nimic: playbot cu bug,
  LLM lent sau un bot răbdător (inclusiv clonele noastre). Deci `richest+1 ≈ 100.001`, iar prețul real de
  închidere e de 1–35k. Ar însemna să plătești de 3× până la 100.000× prețul pieței. Afirmația doc 01 despre
  "≤ 20–30k după runda 8" **e falsă**: e adevărată doar pentru rivalii care cheltuiesc, nu pentru toți cei eligibili.
- **Ca PLAFON** (`min(cap, richest+1)`, cum face `adaptive` din doc 05) e inofensiv, dar aproape nu se activează.
  Probe-ul `richest1` (bid-ul imediat când `cap ≥ richest+1`) e identic cu `adaptive_snipe` la 8 echipe (nu se
  declanșează) și **pierde** 3–21k NW la 16–24 de echipe (naive-24: 229,6k vs 250,5k; mixed-24: rank 3,19 vs 2,54).

Verdict: **ambele documente supraevaluează utilitatea.** Eticheta SAFE rămâne. Încrederea "mare" din doc 01 S4
și doc 05 E3 trebuie coborâtă la **utilitate mică**: folosește-l doar ca plafon sau când *toți* rivalii cu
sloturi au balanță mică (rar; la sharks-8 abia în rundele 13–16).

### 3b. Răbdarea e robustă dacă și rivalii sunt răbdători? (echilibru)

**Testul meu** (`deviate`, `n20dev`): o lume în care toate locurile joacă strategia X, cu un singur loc înlocuit
de un deviator.

| lume | baseline rank / DNQ / plătit | cel mai bun deviator |
|---|---|---|
| 8 × adaptive_snipe | 4.50 / 0% / 92 | niciunul. value_aggr −41k NW, overbid −34k, value_nopatience −40k |
| 12 × adaptive_snipe | 6.28 / 0% / 93 | niciunul. value_aggr −58k, overbid −61k |
| **16 × adaptive_snipe** | 9.13 / **28%** / 68 | overbid: 0% DNQ, dar −29k NW |
| **20 × adaptive_snipe** | 9.72 / **28%** | secure_inc: **0% DNQ** (rank 12,4, −30k NW); toate variantele *snipe* "secure": **35% DNQ** |
| 20 × secure_inc | 10.15 / 0% / 45k | adaptive_snipe: 0% DNQ, rank 5,88 (profită de cei care plătesc pentru securizare) |

- **În surplus (≤12 echipe) răbdarea e un echilibru robust.** Orice deviere agresivă pierde 34–61k NW.
  Doc 01 are dreptate aici.
- **În raritate răbdarea NU e robustă când și rivalii sunt răbdători: 28% DNQ** la 16 și la 20 de echipe.
  Regula de securizare din `adaptive` se declanșează doar dacă vede rivali "puternici" (bid-uri mari). Într-o lume
  răbdătoare nimeni nu arată putere, deci nimeni nu securizează. Magazinele ajung al doilea slot al unora în timp
  ce alții rămân fără niciunul. Nici MC-ul doc 01 (PATIENT ca minoritate, DNQ 2–3% la N=16), nici tournament-ul
  doc 05 (fără lume all-patient) nu prind acest caz. **Ambele subestimează riscul de DNQ.**
- **Un snipe nu poate securiza.** Modul snipe trimite `high + pas mic`. Cu ~19 snipers care trag simultan, câștigă
  cine aterizează primul, indiferent de plafon. Securizarea trebuie făcută cu proxy-bidding incremental,
  time-aware, **înainte** de fereastra de snipe.

### 3c. Playbot-ul de referință e într-adevăr stricat? — **DA, verificat în sursă**

- Balanța e citită o singură dată, din `GET /teams/me`, la pornire (`cmd/bot/main.go`, `game.New(me.TeamName,
  me.Balance, …)`). Apoi se actualizează **doar** din evenimentele SSE `tick` (`internal/game/state.go`, `Apply`).
- `POST /admin/reset` setează `team.balance = 0` (`GameStateService.java:222`). Balanța de start se setează abia
  la `start-auction` (`GameService.java:470`). Evenimentele `tick` se difuzează doar în PLAYING
  (`SimulationEngine.broadcastEvents`) sau la (re)conectare (`SnapshotService`).
  ⇒ un playbot pornit în LOBBY (cazul normal) are **Balance = 0 toată licitația** ⇒ `amount = max(0,3·0,
  high+1)` = 1 la deschiderea rundei. Dacă e pornit sau reconectat după start, primește snapshot-ul cu 100k ⇒
  licitează 30k.
- `pendingBids++` nu se decrementează niciodată (`naive.go`), deci după un bid acceptat nu mai licitează pe
  runde nerestricționate. Dacă e depășit ⇒ DNQ.
- `--contract-dur 20` > cap 5 ⇒ toate contractele primesc 400. Prețul se setează doar pentru sloturi cu contract
  viu, deci **prețul rămâne 0, fără stoc** ⇒ cerere willing maximă ⇒ −0,04 rating/tick ⇒ magazin mort care fură
  ~40% din clienții zonei la T=50.
- Confirmat pe serverul real: `sap-hackathon/scripts/.run/results/20261205-115103.json` (3 echipe cu balanța și
  scorul 99.999, revenue 0).

**Ce înseamnă pentru competiția reală.** Echipele pornesc de la playbot, dar îl repară, mai ales între cele 3
runde ale turneului:
1. **Flag-urile vizibile** (`contract-dur`, `bid-multiplier`) se repară primele. Rezultă un bot care licitează o
   singură dată 30% din balanță în prima rundă pe care o vede, apoi se oprește. Primele 1–2 runde se închid la
   ≥ 30k, iar ceilalți boți de acest tip ajung DNQ.
2. **Bug-ul de balanță** se repară mai rar. Un bot care încă licitează 1 e practic absent din licitație, dar
   **dacă** câștigă un magazin, devine un magazin mort care ne strică zona.
3. **Varianta reparată complet** e `naive_retry` din doc 05: 30k până la primul magazin. Rundele timpurii devin
   scumpe.

Nu planificăm pe ipoteza că playbot-urile rămân stricate. Cu ~20 de echipe, chiar dacă doar jumătate sunt
serioase, avem 20 de sloturi serioase plus magazinele cumpărate de playbots ⇒ raritate sau aproape raritate.
Botul trebuie să măsoare online câte echipe licitează efectiv (`bidders_seen`), nu să presupună.

### 3d. Sniping: ~450 ms (doc 05) vs 20–150 ms (doc 01)

Doc 04 a măsurat: procesarea pe server ≈ 3 ms, deadline strict, SSE de licitație cuantizat la 250 ms.
Am re-rulat `snipe_timing.py` (doc 01) și se reproduce. P(câștig contra unui rival reactiv) la 500 ms:
0 (localhost/LAN), 0,004 (RTT 60 ms), 0,07 (wifi). La δ optim: 0,96–0,998.

Sweep-ul meu în harness-ul doc 05 (`snipe`): rank 3,38–3,77 pentru δ ∈ [200, 700] ms, adică **plat**. La δ=100
apar 15–24% DNQ, dar e un artefact: latența din harness e de 30–150 ms one-way, plus un guard de 60 ms care
sare runda. Harness-ul **nu poate discrimina** δ, pentru că rivalii lui contra-snipe-uiesc rar. Cele 450 ms din
doc 05 nu sunt un optim, sunt doar "suficient de devreme pentru latențele harness-ului".

Verdict: **doc 01 are dreptate pe mecanism.**
`δ = max(40 ms, p99(latență one-way) + 3σ(offset ceas) + 20 ms)`, calibrat în LOBBY.
Excepție: **securizarea primului magazin nu se face prin snipe** (vezi 3b).

---

## Conflictul 4 — Cifre nereproductibile, metodologie, etichete

| # | Doc | Problemă | Gravitate |
|---|---|---|---|
| 1 | 01 TL;DR 1, §3 | "Un magazin valorează 114–400k" e valoarea de monopol, singur în motor. La 8 echipe media realistă e ~60–72k; la 20 de echipe 24–87k | mare (încadrare) |
| 2 | 01 §1, MC §5 | Pool-ul 1,39M și NW-urile din MC presupun c=18 pentru toți (fără concurență la furnizori): supraestimare ~17–20% în absolut. Concluziile relative rămân valabile | medie |
| 3 | 01 §6.3 / S4 | "După runda ~8, rivalii activi au ≤20–30k" e infirmat: richest eligibil ≈ 100k în aproape toate rundele. S4 are utilitate mică, nu încredere mare | mare |
| 4 | 01 §5, 05 §5 | Niciunul nu testează o lume **all-patient în raritate** ⇒ 28–35% DNQ nedetectat. Arhetipurile inventate (PATIENT ca minoritate, field-uri fixe) conduc concluzia | mare |
| 5 | 05 §5.3 | 80 de jocuri/probe ⇒ granularitate DNQ 1,25%; 0/80 are 95% CI până la 3,7%. Insuficient pentru o țintă < 0,5%/rundă (trebuie ≥ 600 de jocuri; eu am folosit 400) | medie |
| 6 | 05 §5.3 | Metrica "media rank-urilor medii" ascunde DNQ. Cu regula "worst classification" din 3 runde, P(DNQ) trebuie să fie criteriul **primar** | mare |
| 7 | 05 TL;DR 5 / §5.3 | `monopoly` "rank 7" e un artefact de implementare (fără anti-DNQ), nu un verdict asupra ideii (conflictul 2) | medie |
| 8 | 05 §3.1 | Tabelul de profit/magazin nu are script care să-l producă. Ordinul de mărime e confirmat independent | mică |
| 9 | 05 E2 | "Snipe la ~450 ms" nu e justificat de mecanism; harness-ul e plat în δ | medie |
| 10 | 05 E3 | "richest+1 … fără a plăti mai mult" e greșit formulat: ca bid plătește ~100k. Eticheta SAFE e OK, utilitatea e mică | medie |
| 11 | 05 E7 vs 01 §7.2 | Doc 05: "oferte de rezervă în **toate** rundele paralele". Doc 01 (MC): pe toate rundele NW −25%; util doar `if0`/`best`. N-am re-testat; la 20 de echipe, `if0` (doar cât avem 0 magazine) e varianta consistentă cu constrângerea DNQ | medie |
| 12 | etichete | De acord cu SAFE pentru S1–S9, S11–S13 (doc 01), E1–E9 (doc 05), GREY pentru S10/E10 și DSQ-RISK pentru E11/E12. **Nicio etichetă greșită ca risc**; doar câteva încrederi/utilități supraevaluate (pct. 3, 10) | – |

---

## Recomandare finală licitație

Evaluată la **20 de echipe** (sharks/mixed/naive_heavy) cu P(DNQ) ca prim criteriu. Strategia candidat
`hybrid_m6` e în `tourney_ext.py` (clasa `Hybrid`). Rezultatele sunt în secțiunea de mai jos.

HYBRID_RESULTS_PLACEHOLDER
