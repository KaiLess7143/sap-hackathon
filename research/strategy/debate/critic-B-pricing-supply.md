# Critic B — rebuttal pentru 02 (preț/rating) și 03 (aprovizionare/scor)

Rol: critic adversarial, dar corect. Toate cifrele noi vin din scripturile din
`research/strategy/scripts/debate/critic-B/`. Output-urile brute sunt salvate lângă ele, în `b*_output.txt`.
Scripturile reutilizează read-only codul agenților 02/03 (`s4_policy_sim.Agent`, `market.py`) și
simulatorul validat `sim-ref`. N-am modificat nimic din doc-urile sau scripturile altor agenți.

```bash
source "/Users/vic/Documents/hackathon sap/sap-hackathon/bot/training/.venv/bin/activate"
cd "/Users/vic/Documents/hackathon sap/sap-hackathon/research/strategy/scripts/debate/critic-B"
export PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref:../../supply:../../pricing"
python b1_supply_at_price.py    # S4 al lui 03 la preț 33 vs 44, 3 modele de rivali (~1 min)
python b1b_smart_worlds.py      # lumi „smart" (rivalii au și ei premium/cancel)
python b1c_safe_hybrid.py       # regula hibridă de furnizor (recomandarea finală)
python b2_refund_schedule.py    # calendarul cancel/replace + „queue farming" (engine)
python b3_price_deviation.py    # prețul meu vs rivali, în lumea cu contracte reale
python b4_free_rival.py         # rival la preț 0 / ieftin în zona noastră
python b5_shield.py             # scutul de la tick 1 în lumea completă
```

**Reproductibilitate.** Am reprodus exact cifrele-cheie din 03: +72.129 / +37.554 / +22.337 la preț 33
(`b1_output.txt`, primul bloc), și tabelul Q6a din 02 (`p6`). Pe cele din 04 le iau ca ground truth.

---

## TL;DR — verdicte

| # | Conflict | Verdict | Corecție | Încredere |
|---|---|---|---|---|
| 1 | Nivelul prețului: 33 (03) vs (R+c)/2 (02) | **02 are dreptate**, iar estimarea lui e chiar conservatoare | În lumea cu contracte reale, optimul e **44–46**, cu +46…+60% NW față de 33, pentru că `c` efectiv e 20–27, nu 18. Toate câștigurile din 03 trebuie scalate ×~0,66 (volum) | mare |
| 2 | Queue premium +72k (03) | **Umflat și fragil** | La 44: +41k doar contra rivalilor care se îngrămădesc toți pe Sandfire la preț de listă. Contra altor rivali: +8k / −4k. Contra rivalilor care dau și ei +1: politica din 03 dă **−32,5k**. Valoarea realistă e **+0…+20k** și se obține doar cu regula hibridă „safe” | mare |
| 3 | Refund-cycle +26…35k | **Mecanism corect, sumă supraestimată** | La 44: **+20,7k** (izolat, fără contention). Calendarul fără gol: replacement-ul se trimite la `endTick−2` al contractului vechi, cancel-ul la `endTick−1`. „Queue farming” e **respins** (1,30× / 1,80× față de 1,133×) | foarte mare |
| 4 | „Rating war contează puțin” (02) vs −0,084/tick (04) | **Ambele au dreptate, în regimuri diferite** | Contra unui rival rațional (±10%) e corect. Contra unui rival care vinde gratis, penalizarea e `−0,05·f/u`, **independentă de prețul nostru**, și pierdem **51–67%** din profitul de duopol. Nu ai cu ce să te aperi prin preț ⇒ **cazul pentru monopol devine mult mai puternic** | mare |
| 5 | Scut la tick 1 | **Consistent, dar mic** | +1,6…+3,0k (+0,8…2%) în lumea completă, iar în duopolul mic din 02 dă 0. Cifra +1,7…3,5% din 02 e valabilă doar dacă prima livrare vine la t≥3 | mare |
| 6 | Etichete și bias | Vezi §6 | F2 din 03: magnitudinea trebuie retrogradată la încredere **mică**. Regula „5a, tranzitoriu” din 02 trebuie revizuită | — |

---

## 1. Nivelul prețului: 33 vs (R+c)/2

**Claim-uri.** 03 rulează toată lumea S4 la preț fix 33 (`s4_policy_sim.py:38`). 02 spune că optimul de profit e
`(R+c)/2 ≈ 42–45` și că bate 33 cu +8…33%.

**Re-derivare.** Profitul pe tick este `π(p) = (p−c)·M·(1−p/R)`, iar `dπ/dp = 0` dă `p* = (R+c)/2`. Asta e corect.
Problema e ce pui în loc de `c`. Trebuie folosit **costul efectiv pe unitate livrată**, nu prețul de listă:

| sursă | c efectiv (cancel la endTick−1, d=5: ×1,133) | p* |
|---|---|---|
| Sandfire 18 | 20,4 (21,5 cu premium 1) | 43 (44) |
| Lantern 22 | 24,9 | 45 |
| Amber/Saltglass 23 | 26,1 | 46 |
| Dawnfire/Frank. 24 | 27,2 | 46 |

**Test în lumea S4** (`b3_price_deviation.py`): contracte reale, coadă reală, 8 echipe × 2 magazine, zone
disputate. Ratingul se mișcă pentru că eu am alt preț decât rivalii. Am făcut 24 de rulări pe celulă.

| politica de supply (pentru toți) | rivali la | eu@33 | eu@40 | eu@44 | **eu@46** | eu@50 |
|---|---|---|---|---|---|---|
| baseline HOLD ladder | 33 | 148k | 202k | 217k | **222k** | 218k |
| baseline HOLD ladder | 44 | 166k | 212k | 227k | **231k** | 222k |
| CANCEL+split, fără 18/19 | 33 | 109k | 157k | 174k | 176k | **179k** |
| CANCEL+split, fără 18/19 | 44 | 131k | 177k | 191k | **196k** | 195k |

Ratingul nostru final scade (de exemplu 2,87 → 2,48 când suntem la 44 și rivalii la 33), dar marja câștigă
clar în 50 de tick-uri.

**Verdict.** 02 are dreptate, iar câștigul real față de 33 e **+46…+60%**, mai mare decât +8…33% din 02.
Motivul: 02 folosește o aprovizionare oracle, cu `c = 18` fix, și nu vede costul real, care e mai mare
(coadă, overflow, furnizori de 22–24). Optimul e plat între 44 și 46 (diferență ≤ 2–3%).

**Ce se întâmplă cu câștigurile din 03 la preț 44** (`b1_output.txt`, `b1c_output.txt`):

| câștig din 03 | la 33 (reprodus) | la 44 | direcție |
|---|---|---|---|
| refund-cycle, izolat fără contention (CANCEL vs HOLD, ambele fără 18/19) | +30,4k | **+20,7k** | scade ×0,68 (vinzi ~8.100 unități în loc de ~11.800) |
| refund-cycle, metoda din 03 (C+s+p1 − H+s+p1, contra baseline) | +34,6k | +21,5k | scade |
| CANCEL+split+premium1 contra baseline herd | +72,1k | +49,6k | scade |
| doar premium-ul (C+s+p1 − C+s) contra herd | +49,8k | +40,7k | scade, dar vezi §2 |
| q = forecast | 250/tick | **~165/tick** (2 magazine) | scade |
| rezervă de cash (2 magazine, d=5, cancel) | 28,5k (18/u) | **~19k (18/u) … ~24k (ladder 22–23)** | scade. Recomand să păstrezi ≥ 25k |
| q = 400 fix (naiv) | −119k | și mai rău relativ (stocul în exces se dublează) | crește |

**Încredere:** mare.

---

## 2. Queue premium +72k

**Claim (03 F2).** `offeredPrice = listă + 1`, plus split, plus submit imediat ⇒ +25…+72k. „Cel mai bun premium
= premium-ul rivalilor + 1.”

**Este capacitatea chiar disputată la 44?** Cererea totală (16 magazine deținute, rating 3) e ≈ **1.264/tick**
(`s3` S3.b la 45). Sandfire + Mirage au 1.214. Deci la 44 furnizorii ieftini sunt plini în proporție de ~96%
dacă *toată lumea* îi vizează. Lantern (724) are oricum loc. Cu cancel-cycle apar vârfuri de 2q la reînnoire,
deci există contention pe 18/19, dar e marginală. Pierderea economică maximă dacă *pierzi mereu*
coada e să cumperi de la 22 în loc de ~18,5: **≈ 3,5/u × 8.200 ≈ 29k, minus 8k cost de premium ≈ 20k**.
Tot ce trece de această limită în cifra de +72k **nu e economie la costul unitar. E stockout**: politica
care pierde coada (baseline-ul din S4) vede doar capacitatea ACTIVE, se întoarce mereu la Sandfire, stă în
coadă și pierde livrări. La 44, baseline-ul vinde 7.266 de unități, față de 8.277 cât vinde politica cu premium.

**Test cu modele diferite de rivali** (`b1`, `b1b`, `b1c`, preț 44, ΔNW față de lumea conformistă):

| rivalii… | CANCEL+split+prem1 ladder (03) | CANCEL+split fără 18/19 | **CANCEL+split+prem1 „safe300”** |
|---|---|---|---|
| baseline, se îngrămădesc pe ladder (ipoteza din 03) | **+49,6k** | +24,5k | +33,1k |
| baseline, furnizori în ordinea id-urilor (ca playbot-ul Go) | +16,7k | −8,8k | +13,5k |
| baseline, ordine aleatoare | +20,4k | −9,7k | +16,6k |
| HOLD+split+**premium1** | **−32,5k** (min −87,5k) | +60,9k | +37,9k |
| CANCEL+split+**premium1** | 0 (conformist) | +55,4k | +38,3k |
| minimul pe lumi | **−32,5k** | −9,7k | **+13,5k** |

`safe300` înseamnă: folosești 18/19 cu premium +1 **doar cât timp capacitatea liberă vizibilă ≥ 300**
(≈ 2× q-ul unui magazin la 44). Altfel mergi la cel mai ieftin furnizor 22–24 care are loc, fără premium.

Observații:
- În lumile „smart”, rezultatul e un **joc de coordonare cu artefacte**. Cine e CANCEL printre rivali
  HOLD+prem1 pierde −22,6k (la 33) sau −32,5k (la 44). Cine e HOLD printre rivali CANCEL+prem1 pierde −37,6k.
  Ambele direcții sunt negative. Cauza: la premium egal, departajarea se face prin id. Ciclul de
  cancel reintră în coadă la 3 tick-uri și cere 2q, deci pierde mai des la „zar”. „Războiul de premium”
  (prem2 contra prem1: +68…70k) e același artefact.
- Lumea conformistă cu premium-uri vinde doar ~5.800–6.500 de unități din ~8.200 de cerere: **toată lumea
  rămâne în stockout din cauza cozii**. Deci riscul dominant nu e costul pe unitate, ci livrările pierdute.

**Verdict.** Mecanismul e corect (coada sortată după `offeredPrice`, apoi FIFO pe id, confirmat de 04 în X2).
Mărimea +72k însă depinde de o singură ipoteză despre rivali. Politica din 03 („ladder + premium 1”)
are cel mai prost caz din tabel (−32,5k). **Valoarea realistă a premium-ului este +0…+20k.** Varianta
robustă e regula hibridă `safe`: pozitivă în toate cele 5 lumi, cu minimul +13,5k. Etichetă: **SAFE**
(regulă documentată). Încredere: mare pe mecanism, **mică** pe magnitudinea din 03.

---

## 3. Refund-cycle: calendar, gol pe raft și queue farming

**Calendar verificat în engine** (`b2_refund_schedule.py`; q=100, Sandfire, d=5, T=50, cerere satisfăcută
integral):

| schedule | cost/unitate (× listă) | tick-uri fără livrare | capacitate maximă folosită |
|---|---|---|---|
| HOLD (replacement la `c+d−1`) | 1,253 | 0 | q |
| **CANCEL-OVL**: replacement trimis la `endTick_vechi − 2`, cancel după tick-ul `endTick_vechi − 1` | **1,139** | **0** | **2q** timp de 1 tick |
| CANCEL-SEQ: cancel + replacement în aceeași fereastră | 1,141 | 1 din 4 (t=5, 9, 13, …) | q |

- **Nu există gol pe raft cu OVL**: contractul nou se activează la tick-ul în care cel vechi livrează ultima
  oară, apoi livrează de la tick-ul următor. Costul e vârful de 2q timp de un tick. Dacă furnizorul nu are
  2q liber, replacement-ul stă un tick în coadă, iar cancel-ul vechiului contract eliberează capacitatea
  (imediat, cf. 04 F9). Rezultatul: o livrare pierdută, adică exact gaura de la SEQ.
- SEQ costă la fel pe unitate, dar cere `q×4/3` și un buffer pe raft de ~1 tick de cerere. Raftul (220–440)
  are loc pentru asta la 44, unde cererea e 50–170 pe magazin.
- **Regula:** OVL pe furnizorul la care capacitatea liberă vizibilă ≥ q + marjă. Altfel trimiți replacement-ul la
  alt furnizor (tot OVL), nu în coadă.

**Queue farming (04: „refund-ul e și mai mare dacă ai stat în coadă”).** Formula exactă, cu w tick-uri de
coadă și cancel la `endTick−1`: `cost/unitate = (d − 0,8·(2+w)) / (d − 2 − w)`. Pentru d=5 dă
**w=0: 1,133; w=1: 1,30; w=2: 1,80**. Verificat în engine pentru w=0 și w=1, iar w=2 se potrivește cu
măsurătoarea din 04: 600 − 384 = 216 pentru o livrare de 120, adică 1,8×. Refund-ul crește în valoare
absolută, dar **plătești d tick-uri pentru mai puține livrări**. Deci statul deliberat în coadă e strict mai
prost. **RESPINS** (nu e nici măcar GREY: pierzi bani).

**Câștigul net pe joc:** `(1,25 − 1,133) × c × unități` ≈ 2,1…2,6/u. La 44 asta înseamnă **≈ +20k**
(măsurat +20,7k), nu +26…35k.

**Etichetă: SAFE.** Formula *și* exemplul numeric din manual („cancelled after tick 13 … 5 − (13 − 11) = 3
remaining ticks”, deși au mai rămas doar 2 livrări) arată exact supra-numărarea. Organizatorii au publicat
regula, iar noi folosim doar `DELETE /contracts/{id}`, documentat. Un organizator ar putea s-o numească
„quirk”, dar nu are o bază rezonabilă pentru DSQ. Păstrați garda din 03: verificați delta de balance la
primul cancel și reveniți la HOLD dacă formula a fost schimbată. Încredere: foarte mare.

---

## 4. „Rating war contează puțin” vs −0,084…−0,091/tick

**Reconciliere.** Cele două afirmații nu se contrazic. 02 Q5a dă chiar el −0,089/tick pentru un rival gratuit
care vinde 200, deci e consistent cu 04. Diferența e de interpretare: 02 îl numește „efect tranzitoriu”.
Identitatea exactă: dacă rivalul vinde f unități la preț 0 și noi vindem u la orice p>0, atunci
`avg = p·u/(u+f)` și termenul nostru de preț e **`−0,05·f/u`, independent de p**. Live (04): f=150,
u≈90 ⇒ −0,083 ✓.

**Test** (`b4_free_rival.py`; duopol, populație 400, T=50, c=20,4; NW = profitul nostru):

| rivalul din zonă | NW-ul nostru cu cel mai bun preț | ratingul nostru final | față de rival normal@44 |
|---|---|---|---|
| (monopol, fără rival) | 232k @44 | — | ×2,0 |
| mort (deținut, fără stoc) | 140k @44 | 3,16 | +22% |
| normal @44 | 114,5k @40–44 | 3,16–3,26 | 0 |
| naive_retry @28, 60/tick | 117k @40 | 2,89 | ≈0 |
| naive @21, servește tot pool-ul | 96k @40 | 1,93 | −16% |
| **gratuit, 50/tick** | 95k @40 | 1,90 | −17% |
| **gratuit, 150/tick (jocul C live)** | **56k @40** | **0,50** | **−51%** |
| gratuit, servește tot pool-ul | 38k @40 | 0,50 | −67% |

Contra unui rival gratuit, coborârea prețului **nu ajută** (25 ⇒ 26k), iar „scutul permanent” dă 0 venit.
Cel mai bun răspuns rămâne prețul ~40: nu urmărești rivalul în jos și nu te scutești cât ai stoc.

**Verdict.**
- 02 are dreptate pentru rivali raționali (±10% față de medie): diferența e de ordinul 0–2%.
- 02 subestimează cazul dumper-ului. Contra unui bot care uită prețul sau pune o marjă de 1,2× peste
  furnizor, pierderea e de **17–67%** din profitul de duopol și **nu există apărare prin preț**.
  Playbot-ul Go setează prețul în același tick cu primul contract, deci nu vinde gratis. Un bot cu
  `PUT /pricing` eșuat ar vinde însă, iar boții „naivi” cu prețul = 1,2 × furnizor (21) sunt foarte plauzibili.
- **Concluzie strategică.** Monopolul valorează ~2× față de un duopol normal și 2,5–6× față de un duopol
  cu dumper. Pentru licitație, magazinele din zone disputate trebuie depreciate cu riscul de dumper. Pentru
  magazinele multi-zonă, diluarea din zona-monopol (02 Q7) e singurul „scut” parțial.
- **Etichetă: SAFE** (observație). Încredere: mare pe mecanism, medie pe frecvența dumper-ilor reali.

---

## 5. Scutul de preț ≥ R când raftul e gol

| sursă | cifră | condiție |
|---|---|---|
| 02 p6 | 0% (t=2), +1,7% (t=3), +3,5% (t=6) | duopol mic, populație 400 |
| 03 S4 | ~+3k „în zgomot” | preț 33, lumea completă |
| 05 E1 | +0,5…4,3k | turneu |
| **b5 (eu)** | **+1,6…+3,0k (+0,8…+2,0%)** | lumea completă, la 33 și la 44, prima livrare la t=2 |

**Verdict.** Cifrele sunt consistente. În cazul normal (contractele trimise imediat la tick 0, cf. 04 T2)
există un singur tick gol, deci câștigul e **~2k**. Cifra +1,7…3,5% din 02 apare doar dacă prima livrare
întârzie (t≥3). În duopolul mic, câștigul de la t=2 se pierde la rotunjire, iar pe hartă reapare. Pentru
un monopolist câștigul e 0. Mai util decât scutul de la tick 1 e **scutul în timpul golurilor de
supply** (cozi), unde fiecare tick gol costă −0,04. **SAFE**, cost zero, îl implementăm. Încredere: mare.

---

## 6. Cifre nereproductibile, bias, etichete cu care nu sunt de acord

1. **Bias de supply idealizat (02).** Aprovizionarea oracle cu `c = 18` fix subestimează `c` efectiv ⇒ p* real
   e cu 2–4 mai mare (44–46). În plus, 02 nu vede niciodată stockout din cauza cozii.
2. **Bias de preț și de rivali (03).** Prețul 33 umflă volumul cu ~45%. Modelul de rivali („toți se
   îngrămădesc pe ladder la listă și văd doar ACTIVE”) produce F2 +72k, „−37,6k dacă treci pe HOLD” și
   „premium war +69,7k”. Toate trei sunt artefacte de coordonare, nu valori robuste. Eticheta F2 rămâne
   SAFE, dar **încrederea pe magnitudine trebuie coborâtă de la „medie” la „mică”**.
3. **03 F1, „+26…+35k indiferent de lungime”.** Supraestimat la prețul corect (+20k la 44). Cifra din 03
   „în lume unde toți sunt smart, cine nu-l folosește pierde ~37k” e artefact (vezi §2).
4. **02 §5a, „efect tranzitoriu”.** Nu sunt de acord. La un bot care nu pune niciodată preț efectul
   ține tot jocul și e cel mai mare factor de rating din zonă (§4).
5. **02 p9 (+8…33% față de 33).** Nu l-am rerulat. Testul meu independent din lumea S4 dă o direcție
   identică și o magnitudine mai mare (+46…60%), deci concluzia lui 02 rămâne valabilă.
6. **04 T1, „recuperează mai mult” la contracte din coadă.** Corect ca valoare de refund, dar înșelător
   ca strategie (§3).
7. **03 s4, prag `contested()`.** E calculat la R/2 (prețul 33), deci la 44 setul de furnizori „contestați” e
   altul. Efectul e minor, pentru că regula `safe` îl înlocuiește.

---

## Recomandare finală: preț + aprovizionare

```text
PARAMETRI (la runtime): R = k·avg(list), d = D_max (=5 la T=50), p_pen = 20%, SHIELD = ceil(R)
c_eff(s) = (list_s + prem_s) · (1 + 2·p_pen/(d−2))       # 1,133× la d=5; HOLD: d/(d−1)

PREȚ (per magazin, per tick):
  stoc_proiectat == 0 (tick 1, gol de supply)      -> SHIELD (66)
  monopol de zonă                                  -> round((R + c_eff_marginal)/2)  ≈ 43 (Sandfire) … 46 (24-tier)
  zonă disputată, rivali raționali                 -> același p*, minus δ = min(3, round(L/18)) la început
                                                      (rampă din 02; valorează < 2% la T=50)
  zonă cu dumper (avg dedus < 0,6·p sau rival la 0) -> rămâi la ~40; NU urmări în jos; scut doar dacă stocul e 0
  stoc < cerere                                    -> max(p*, R·(1 − S/M))   (price-to-stock)
  ultimul tick                                     -> round((R + 18)/2) = 42

APROVIZIONARE:
  q_store = ceil(forecast_willing(prețul NOSTRU, ratinguri publice) · 1,03), cu stoc + q ≤ raft
  d = D_max; mod CANCEL dacă d ≥ 3 și 2·p_pen < 1
  cancel: după tick-ul endTick−1 (după d−2 livrări)
  replacement: trimis în fereastra de după tick-ul endTick−2 al contractului vechi (OVL),
               imediat după evenimentul `tick` (tie-break FIFO)
  alegerea furnizorului ("safe"):
     18/19 cu offeredPrice = listă + 1 DOAR dacă capacity − usedCapacity ≥ max(300, 2·q)
     altfel cel mai ieftin 22–24 cu capacity − usedCapacity ≥ q + 50, la preț de listă (fără premium)
     split pe furnizori doar pe capacitate VIZIBIL liberă
  contract încă QUEUED la fereastra următoare -> cancel imediat (80%) și resubmit pe un furnizor cu loc;
     nu-l lăsa niciodată să aștepte (fiecare tick de coadă: 1,133 -> 1,30 -> 1,80)
  final: fără semnări la c ≥ N−1; tail cu d = k+2; țintă stoc ~0 la N
  cash după licitație: ≥ 25k pentru 2 magazine la 44 (T=50); pentru T mai lung, d = min(D_max, cash/(q·preț))
  gardă: la primul cancel compară refund-ul cu 0,8·2·q·preț; dacă diferă -> HOLD
```

Impact estimat (față de baseline-ul „HOLD la listă, preț 33”): prețul 44–46 aduce **+46…60%**, iar
aprovizionarea „safe” cu cancel-cycle aduce **+13…+38k** în orice lume de rivali testată. Scutul aduce ~+2k.
