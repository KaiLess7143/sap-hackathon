## Context

- Sursa strategiilor: `research/strategy/STRATEGII.md` (S1–S13) și `00-CUM-FUNCTIONEAZA-JOCUL.md`.
  Cifrele vin din simulatorul aliniat la server (PR #13), cu 20 de echipe.
- Pipeline-ul echipei este `openspec/PIPELINE.md`. Boții cu reguli se livrează la 21:00 / 22:00 EET,
  iar experții încep antrenarea pe Colab și trebuie gata la 02:30.
- Nota lui Patrick din `catalog-strategies/notes/claude.md`: orice bot trebuie să comande cel mult
  `capacity_per_tick − usedCapacity` de la furnizor. Altfel contractul rămâne QUEUED și expiră.
  Fără această regulă, comparațiile măsoară bug-ul, nu strategia. Toți cei 15 o respectă (D1, „bază comună”).
- Viteză măsurată pe Mac (2026-12-05, un nucleu): un joc cu 20 de echipe durează ≈0,08 s la 50 de
  tick-uri și ≈0,2 s la 200 de tick-uri.

## Decisions

### D1. Cei 15 boți

**Bază comună (`TunableBot(StrongBot)`), valabilă pentru toți:**
- cantitatea comandată nu depășește capacitatea liberă a furnizorului;
- regula anti-DNQ S1, cu parametri diferiți de la bot la bot;
- doar apeluri suportate de `live.py`: `submit_bid`, `set_price`, `sign_contract`, `cancel_contract`.

| # | Nume | Idee (strategii) | Parametri tunați de MLP (interval, default) | Înlocuiește stilul existent |
|---|---|---|---|---|
| 1 | `champion` | toate S1–S13, configurația câștigătoare din ablație | secure_frac (0.4–0.95, .65), margin_rounds (0–4, 2), price_offset față de p* (−8..+8, 0), premium (0–5, 1), buffer (0.9–1.2, 1.03), reserve (5k–35k, 15k) | `adaptive`, `dynamic_economist` |
| 2 | `dnq_guard` | S1 strict (regula doc05, scarcity „strong”), apoi joacă sigur | secure_frac (0.6–1.0, .85), margin_rounds (1–5, 2), price_offset (−5..+5, 0), reserve (10k–40k, 25k) | — |
| 3 | `secure_first` | cumpără magazinul #1 devreme, la orice preț ≤ cap | first_cap_frac (0.4–1.0, .7), second_store (0/1 prag 0.5, 0), price_offset, premium | `high_bidder` |
| 4 | `sniper` | S9: bidează doar în ultimele ms ale rundei, pas mic peste high | snipe_ms (250–900, 450), step_frac (0.01–0.2, .05), cap_frac (0.4–1.0, .65), price_offset | — |
| 5 | `bargain_hunter` | magazine necontestate (12/24 s-au vândut cu ~1000 pe server); așteaptă rezerva | patience (0–2, 1), max_cheap (500–8k, 3k), fallback_cap_frac (0.3–0.9, .6), price_offset | — |
| 6 | `two_store` | S8+S9: obiectiv explicit 2 magazine (1,8 magazine bat 1 magazin cu 40–80k) | second_cap_frac (0.3–0.9, .5), secure2 (0/1), reserve, buffer | `zone_portfolio` |
| 7 | `monopoly_hunter` | zonă mică fără rivali: fără termenul de preț în rating | max_rivals (0–2, .9), monopoly_bonus (0–1, .5), price_offset (0..+15, +6) | — |
| 8 | `bigzone_fighter` | zone mari, preț agresiv | top_k (2–12, 8), max_frac (0.2–0.8, .4), undercut (0–15, 8) | — |
| 9 | `margin_shield` | S2+S7: preț peste p*, scut R când raftul e gol | price_offset (0..+15, +6), shield_on (0/1, 1), buffer (0.8–1.1, .95) | — |
| 10 | `rating_cutter` | preț mic pentru rating, apoi crește (versiunea corectă a lui `price_cutter`) | start_offset (−15..0, −8), ramp_ticks (5–60, 20), end_offset (−5..+8, 0) | `price_cutter`, `style_switcher` |
| 11 | `queue_jumper` | S3+S6: contracte la list+premium, trimise primele, la tick 0 | premium (1–5, 2), headroom (0–0.5, .25), qty_frac (0.5–1.0, .9) | `supplier_hoarder` |
| 12 | `lean_jit` | contracte scurte, spread pe 2–3 furnizori, stoc minim | duration (1–max, 3), n_suppliers (1–3, 2), buffer (0.85–1.1, 1.0) | `multi_supplier` |
| 13 | `refund_cycler` | S4+S11: anulare la endTick−1, durate „coadă”, endgame la c=18 | cycle_on (0/1, 1), tail_ticks (0–5, 2), endgame_price_offset (−10..0, −4) | — |
| 14 | `cash_fortress` | S10: un singur magazin ieftin, rezervă mare, zero risc | max_bid_frac (0.1–0.5, .25), reserve (20k–50k, 30k), price_offset | `conservative_investor` |
| 15 | `rival_reader` | S12: detectează dumperi/rechini din leaderboard și zone-stats și schimbă tactica | dump_threshold (0–30, 15), react_price_offset (−10..+10, 0), switch_tick (0–1, .3) | `fast_adaptive` |

`strong` și `sloppy` rămân stiluri de adversar slab sau mediu în ligă, dar nu se tunează.
Testul de independență din `catalog-strategies` (D4) decide care dintre cei 15 se contopesc.
Tuning-ul rulează însă pe toți 15, pentru că și cei contopiți rămân adversari utili în ligă.

### D2. MLP-ul de parametri

- Arhitectură **recurentă** (memorie în joc, vezi D10):
  `[x (29), h (8)] → Linear 32 → tanh → Linear (K + 8)`. Primele K ieșiri sunt parametrii,
  iar ultimele 8 dau noua stare `h' = tanh(...)`. `h` pornește de la 0 la începutul fiecărui joc.
  Rețeaua are ≈ 1.200 + 33·K ponderi, sub 1.500 per bot.
- Ieșire: `p_i = lo_i + (hi_i − lo_i) · sigmoid(z_i)`. Parametrii întregi se rotunjesc, iar cei binari
  se compară cu pragul 0,5.
- Inițializare: stratul final are ponderi 0, iar bias-ul este `logit((default − lo)/(hi − lo))`.
  **La pasul 0, botul e identic cu varianta cu reguli.** Antrenarea poate doar să-l îmbunătățească
  față de punctul de plecare. Nu se poate întâmpla să înceapă de la zero, ca la PPO.
- MLP-ul se evaluează la fiecare decizie: o dată per pas de licitație și o dată per tick în PLAYING.
  Costul e neglijabil, pentru că se face în numpy, fără torch.

**De ce ES și nu backprop sau PPO:** simulatorul nu e diferențiabil și recompensa vine o singură
dată, la final. Parametrii sunt puțini (<1.000), un regim în care ES e eficient și foarte ușor de
paralelizat pe CPU. PPO-ul actual a stagnat la 36k.

### D3. Intrările MLP-ului (doar date publice și starea proprie, la fel ca pe server)

| # | Feature | Normalizare |
|---|---|---|
| 1 | faza (0 = licitație, 1 = playing) | — |
| 2 | runde de licitație rămase / total | 0–1 |
| 3 | magazine deținute | /2 |
| 4 | cash / cash inițial | — |
| 5 | rivali fără magazin / echipe | 0–1 |
| 6 | magazine rămase / echipe | 0–1 |
| 7 | V(magazin curent) / V mediu | — |
| 8 | high bid curent / V(magazin curent) | — |
| 9 | cash-ul maxim al unui rival / cash propriu | clip 0–3 |
| 10 | tick / total tick-uri | 0–1 |
| 11 | vânzători în zona mea | /5 |
| 12 | rating propriu | 0–1 |
| 13 | stoc / capacitatea raftului | 0–1 |
| 14 | capacitatea liberă a furnizorului ieftin / cererea mea | clip 0–2 |
| 15 | percentila mea în leaderboard (score) | 0–1 |
| 16 | număr de echipe / 24 | — |

În licitație, feature-urile 10–15 sunt 0. În PLAYING, 2 și 6–8 sunt 0.

**Feature-uri de memorie despre rivali (17–28), calculate din `PublicMemory`, vezi D10.**
Sunt agregate statistic peste toți rivalii (fracții, medii, maxime), deci au aceeași dimensiune
oricâte echipe ar fi și nu depind de ordinea sau de id-ul echipelor.

| # | Feature | Sursă |
|---|---|---|
| 17 | fracția de rivali „rechini” (bid mediu / V > 0,8) | bid-uri văzute în licitație |
| 18 | bid-ul maxim al unui rival / V, din jocul curent | idem |
| 19 | fracția de rivali care au licitat deja | idem |
| 20 | fracția de rivali „dumperi” (preț < c + 5 sau venit/tick mare la rating mic) | zone-stats + leaderboard |
| 21 | prețul mediu al rivalilor din zona mea / R | zone-stats |
| 22 | tendința prețului rivalilor din zona mea (EMA a diferenței pe tick) / R | idem |
| 23 | gradul de ocupare al furnizorului ieftin, EMA pe 5 tick-uri | suppliers |
| 24 | creșterea cash-ului meu față de mediana rivalilor, EMA | leaderboard |
| 25 | fracția de rivali cunoscuți din jocurile anterioare | memoria între jocuri |
| 26 | agresivitatea medie la licitație a rivalilor cunoscuți, din jocurile anterioare | idem |
| 27 | fracția de rivali cunoscuți ca dumperi în jocurile anterioare | idem |
| 28 | locul meu mediu în jocurile anterioare din serie (percentilă) | idem |
| 29 | cât de mult seamănă rivalii cunoscuți, până acum în jocul curent, cu ce făceau în jocurile anterioare (0 = s-au schimbat complet, 1 = identici) | memoria între jocuri + jocul curent |

Feature-ul 29 îi spune rețelei cât să se bazeze pe memoria veche. Dacă rivalii și-au schimbat
stilul între runde, valoarea scade și botul trece pe ce vede în jocul curent (17–24). Cu el,
intrarea `x` are 29 de valori, nu 28.

**Nicio intrare nu identifică harta** (D11): nu există id-uri de magazin, de zonă sau de furnizor,
nici valori absolute de populație, preț sau cash. Totul e raport sau percentilă față de harta curentă:
V/V mediu, prețuri / R, cash / cash inițial, tick / total.

### D4. Algoritmul de tuning

1. **Faza A, CMA-ES pe bias-uri** (K dimensiuni, parametri constanți): 30 de generații, populație
   4+3·ln K ≈ 10, 12 jocuri per candidat. Găsește rapid valorile fixe bune; e echivalentul unei
   ablații automate.
2. **Faza B, OpenAI-ES pe tot MLP-ul**, pornind din faza A: 100 de generații, 24 de perechi antitetice
   (populație 48, pentru că rețeaua recurentă are mai multe ponderi), σ = 0,03, Adam cu lr 0,01,
   fitness transformat în ranguri, 4 serii × 3 jocuri = 12 jocuri per candidat.
3. **Common random numbers:** într-o generație, toți candidații joacă pe aceleași seed-uri, cu
   aceiași adversari pe aceleași locuri. Diferența de fitness vine astfel din parametri, nu din noroc.
4. Se acceptă rezultatul fazei B doar dacă bate faza A pe seed-uri noi (200 de jocuri, interval
   pereche 95% > 0). Altfel se exportă A, adică parametri constanți. Așa nu exportăm niciodată ceva mai prost.

### D5. Fitness-ul (de ce nu media net worth-ului)

În competiție contează **clasarea cea mai slabă** din 3 runde, iar un DNQ e catastrofal. Unitatea de
evaluare este deci o **serie de 3 jocuri**, ca în concurs. Cele 3 jocuri **nu sunt identice**,
pentru că și în concurs se schimbă ceva între runde:
- de fiecare dată o **hartă random nouă și setări noi** (D11);
- **aceleași nume de echipe** (memoria între jocuri are ce folosi), dar adversarii se schimbă între
  jocuri. Din jocul 2, fiecare adversar, independent:
  - în 60% din cazuri își păstrează stilul și parametrii;
  - în 25% din cazuri își păstrează stilul, dar parametrii i se perturbă cu ±20%, ca o echipă care
    și-a reglat botul în pauză;
  - în 15% din cazuri trece la alt stil din ligă, ca o echipă care și-a schimbat strategia;
- **componența lobby-ului se schimbă:** între jocuri 0–15% dintre echipe ies și 0–15% intră cu nume
  noi, deci mărimea lobby-ului variază și ea;
- **ordinea locurilor și latențele** se trag din nou la fiecare joc.

Botul nostru e singurul care rămâne același în serie (aceleași ponderi). Memoria lui `h` se
resetează la fiecare joc, iar memoria pe nume de echipă se păstrează.

Fiecare joc primește percentila net worth-ului printre echipele din lobby (0–1), sau **−1 dacă botul
n-a avut magazin**.

`S(serie) = media celor 3 percentile + 0,5 · minimul lor`
`F(candidat) = media S peste cele 4 serii evaluate` (= 12 jocuri)

Termenul cu minimul împinge spre boți fără jocuri foarte proaste, adică exact ce cere formatul.
Media net worth-ului absolut se raportează separat, ca să vedem și câți bani se fac, dar nu se
optimizează direct: în lobby-uri diferite scara banilor e diferită.

### D6. Liga

- Pentru fiecare serie se trag aleator mărimea lobby-ului ({8, 12, 16, 20, 24}, cu ponderi
  1, 1, 2, 4, 2) și adversarii. Pentru fiecare joc din serie se trage o hartă nouă (D11).
- Locurile adversarilor se umplu așa: 60% din ceilalți 14 boți (versiunea lor curentă, tunată
  sau nu), 25% din stilurile existente (`strong`, `sloppy`, `dynamic_economist`...), 15% din
  snapshot-urile PPO v5 (PPO40, storefirst100, official_100).
- **Runda 1:** fiecare bot se tunează contra celorlalți netunați. **Runda 2:** se reia tuning-ul
  contra versiunilor din runda 1, câte 40 de generații de fază B fiecare. Două runde ajung pentru ca
  boții să nu se specializeze pe adversari naivi. O a treia rundă nu încape în timp.
- **Hold-out:** 2 stiluri (`style_switcher` și `zone_portfolio`) și seed-urile ≥ 10.000 nu apar
  niciodată în tuning. Pe ele se face evaluarea finală, prin harness-ul lui Jerry (`evaluate-candidates`).

### D7. Bugetul de calcul și Colab

- Per bot: faza A ≈ 30 × 10 × 12 = 3,6k jocuri, faza B ≈ 100 × 48 × 12 = 58k jocuri, runda 2 ≈ 23k
  jocuri. În total ≈ 85k jocuri × ~0,12 s ≈ 2,8 ore-nucleu. Pe hărțile random durata medie a unui
  joc e similară, pentru că tick-urile 30–250 au media apropiată de jocul măsurat.
- Pentru 15 boți: ≈ 42 de ore-nucleu. Pe un runtime Colab Pro cu 8 vCPU asta înseamnă ≈ 5,3 ore.
  Cu **3 notebook-uri în paralel, câte 5 boți fiecare**, scade la ≈ 1,8 ore în total, din care
  runda 1 ≈ 1,3 ore. Dacă depășim calendarul, faza B coboară la 70 de generații.
- GPU-ul nu ajută: MLP-ul e minuscul, iar timpul se duce în simulator. Pe Colab se alege runtime CPU
  High-RAM, iar `multiprocessing.Pool(os.cpu_count())` rulează câte un joc per proces.
- Checkpoint în Google Drive după fiecare generație (vectorul de ponderi + starea Adam/CMA), ca o
  sesiune întreruptă să continue de unde a rămas.
- Acces la repo: repo-ul e privat. Notebook-ul face clone cu un token GitHub read-only, citit din
  Colab Secrets (`GH_TOKEN`), nu scris în notebook.
- Timpul real per joc pe engine-ul din `main` se măsoară la task 1.3. Dacă e peste 0,2 s, jocurile
  per candidat scad de la 12 la 8.

### D8. Calendar (2026-12-05/06, EET)

| Ora | Pas |
|---|---|
| 19:45–21:00 | `TunableBot` + `param_mlp.py` + primii 6 boți (1, 2, 4, 6, 11, 13); push imediat, ca Patrick să poată începe |
| 21:00–22:00 | ceilalți 9 boți + smoke test (20 de seed-uri, ≥ 18/20 cu magazin) |
| 21:30–22:30 | `tune_es.py` + notebook; probă locală cu 2 generații |
| 21:00–22:00 | în paralel cu boții: `map_gen.py` + feature-urile de memorie (D10, D11) |
| 22:30–23:50 | Colab: runda 1 (3 notebook-uri × 5 boți) |
| 23:50–01:15 | Colab: runda 2 + validarea A vs B pe Default și pe hărți random nevăzute |
| 01:15–01:45 | export `tuned/*.json`, tabel de rezultate, notă către Patrick |

### D9. Legătura cu pipeline-ul MoE

- Boții netunați se livrează la 22:00, așa cum cere `catalog-strategies`. Patrick poate începe
  imitația pe ei, ca să nu fie blocat.
- Versiunile tunate apar în jurul orei 01:45. Patrick decide dacă își re-antrenează experții pe
  profesorii tunați, cu fine-tuning scurt, și noi îi dăm datele în nota din `notes/kayus.md`.
  Indiferent de decizie, versiunile tunate intră în liga MoE ca rivali și în selecția finală,
  ca „cel mai bun bot cu reguli”.
- Ponderile stau în git (`bot/training/tuned/*.json`, < 10 KB fiecare), nu pe Hugging Face. Așa
  `live.py` nu depinde de autentificarea pe HF în ziua concursului. Regula „fără .pt în git” se
  respectă: acestea sunt JSON-uri mici, nu checkpointuri torch.

### D10. Memoria: botul își actualizează strategia după ce fac ceilalți

Memoria are trei niveluri, de la cel mai sigur la cel mai flexibil:

1. **Memorie explicită în joc** (feature-urile 17–24). Codul ține din `PublicMemory` statistici
   despre fiecare rival: bid-urile văzute, cash-ul, venitul pe tick, prețurile din zone-stats și
   ocuparea furnizorilor. Apoi le agregă (fracția de rechini, de dumperi, tendința prețului în zona
   mea). Statisticile se actualizează la fiecare poll de licitație și la fiecare tick, așa că MLP-ul
   vede la fiecare decizie cum se poartă ceilalți **acum**. Reacția e învățată: de exemplu, dacă
   fracția de rechini crește, plafonul de licitație pentru magazinul #2 poate scădea.
2. **Memorie învățată în joc** (starea recurentă `h`, 8 numere, D2). Rețeaua își poartă singură
   un rezumat de la un pas la altul și poate învăța tipare pe care nu le-am codat explicit. Exemplu:
   „rivalul a coborât prețul de 3 ori la rând, deci e un dumper, nu un accident”. Cu ES, o rețea
   recurentă se antrenează la fel ca una simplă, fără probleme de gradient.
3. **Memorie între jocuri** (feature-urile 25–28). Se folosește memoria per `teamName` din
   `define-agent-interface` (salvată după joc, încărcată la începutul următorului). În concurs
   echipele sunt aceleași în cele 3 runde, așa că din runda 2 botul știe de la început cine e agresiv
   la licitație și cine face dumping. În antrenare se reproduce exact asta: seriile de 3 jocuri (D5)
   au aceiași adversari, cu aceleași nume.

Am ales această combinație în locul unui LSTM mare sau al unei atenții peste toți rivalii: cu doar
4 serii per candidat, o rețea mare n-ar putea fi antrenată cu ES în timpul disponibil. Agregatele
explicite fac partea grea, iar `h` acoperă restul.

### D11. Hărți și simulări random: botul nu are voie să învețe harta

Fiecare joc rulează pe o **hartă generată aleator** (`bot/training/simulator/map_gen.py`, nou) și
cu setări random. Harta Default apare doar în 20% din jocuri, ca să rămână reprezentată, dar să nu
domine.

| Ce se randomizează | Interval |
|---|---|
| zone | 5–12, populație 150–600 fiecare |
| magazine | raportul magazine / echipe între 0,6 și 1,6 (minim 8); fiecare acoperă 1–3 zone (suprapuneri random) |
| capacitatea raftului | 150–500 |
| furnizori | 4–10, preț pe unitate 14–30, capacitate scalată astfel încât capacitatea totală / cererea totală să fie între 0,6 și 1,5 |
| cash de start | Default × (0,5–1,5) |
| tick-uri de joc | 30–250 |
| echipe | 8–24 (D6) |
| latență de rețea per echipă | 20–150 ms (contează pentru snipe) |
| ordinea locurilor | random, ca nimeni să nu fie mereu primul la FIFO |

- Generatorul produce un dict în formatul snapshot-ului de server și îl încarcă prin
  `map_loader.load_runtime_map(snapshot)`, care există deja. Simulatorul nu se modifică.
- **Regulile jocului nu se randomizează** (formula de cerere, refund, rating, cooldown). Ele sunt
  fixe pe server. Se randomizează doar ce poate diferi de la o rundă la alta.
- Evaluarea finală (task 4.3) se face separat pe Default și pe 200 de hărți random nevăzute. Dacă
  un bot e bun doar pe Default, se vede imediat.

## Risks / Trade-offs

- **Hărțile random costă puțin pe Default:** un bot general poate fi cu câteva procente sub unul
  specializat pe Default. Acceptăm costul, pentru că nu știm ce hartă și ce setări se folosesc în
  runde, iar o specializare greșită poate duce la DNQ. Cei 20% de jocuri pe Default limitează pierderea.
- **Memoria poate fi păcălită:** un rival care își schimbă stilul între runde induce în eroare
  memoria între jocuri. De aceea feature-urile 25–28 sunt doar intrări, nu reguli fixe. Seriile
  antrenează explicit acest caz (15% schimbă stilul, 25% își reglează parametrii), iar feature-ul 29
  îi arată rețelei când memoria veche nu mai e valabilă.

- **Supra-adaptare la ligă:** boții pot învăța să bată exact cei 14 colegi. Riscul e atenuat de
  stilurile existente, de snapshot-urile PPO, de hold-out și de mărimile variabile de lobby.
- **Diferența simulator–server:** timpii de licitație (`snipe_ms`) depind de latența reală. De aceea
  `snipe_ms` are interval limitat (250–900) și se verifică pe serverul local înainte de concurs.
- **Zgomot:** 12 jocuri per candidat dau un fitness zgomotos. Common random numbers, fitness-ul pe
  ranguri și validarea finală pe 200 de jocuri țin zgomotul sub control.
- **Timp:** dacă boții întârzie, se tunează întâi primii 6, care au impactul cel mai mare.

## Implementare (2026-12-05, scrisă fără rulare, conform `openspec/RUNS.md`)

Deciziile de mai jos înlocuiesc punctele corespondente din D1, D2, D4, D6–D8 și D11.

- **Boții nu se modifică.** `TunedBot` (în `param_mlp.py`) schimbă doar `CatalogBot.cfg` înainte de fiecare decizie.
  Profesorii experților rămân exact cei din `catalog-strategies`.
- **Boți:** cei din `CATALOG` (17), nu lista D1; `rating_cutter` și `refund_cycler` nu există.
- **Parametri:** același spațiu pentru toți (13), plus 0–2 specifici selecției; `snipe_ms` rămâne fix (pasul de 1000 ms).
- **D2:** ieșirea este `clip(default + (hi − lo)·tanh(z), lo, hi)`, ca la pasul 0 să fie exact default-ul și când
  default-ul stă pe marginea intervalului.
- **D4:** faza A folosește cross-entropy diagonal (fără dependență de CMA). Se exportă doar o variantă care bate
  botul netunat pe 200 de serii nefolosite (interval pereche 95% > 0).
- **D5/D6:** fără snapshot-uri PPO v5 (checkpoint-urile nu sunt în git). Adversari: 60% catalog, 40% stiluri vechi,
  fără cele trei hold-out ale lui Jerry. Seed-uri de tuning 100–3999, de validare 4100–4299.
- **D7/D8:** rulează prin `runs/requests/` pe runner-ul lui Patrick, fără notebook și fără Drive; checkpoint-urile
  `.ckpt.npz` sunt în folderul `results/`, iar aceeași comandă reia de unde a rămas.
- **D11:** capacitatea totală a furnizorilor este 0,8–2,8 din cererea estimată (Default e ≈2,6, în afara intervalului
  0,6–1,5 propus). Latența nu se simulează; ordinea cererilor se amestecă la fiecare pas.

### Corecție după prima rulare (2026-12-05 22:15 EET)

Rularea `20261205-2029-kayus-tune-round1` a arătat cam 0,55 s pe joc cu 2 vCPU. La acest ritm o
generație din faza B (576 de jocuri) durează ~5 minute, iar validarea pe 200 de serii ~16 minute, mai
mult decât partea unui bot. Starea se pierdea la oprirea sesiunii Colab. Decizii:

- Faza B e oprită implicit (`--gen-b 0`): câteva generații pe câteva mii de ponderi nu învață nimic.
  Rămâne faza A (11–15 setări constante), deci boții tunați din runda asta **nu** se adaptează în joc.
- Validare pe 100 de serii. Timpul ei se estimează din viteza măsurată și se păstrează deoparte.
- `--hf-prefix`: checkpointul, raportul și JSON-ul exportat se salvează în `UPBee/spicerush-moe`;
  un bot cu raport e sărit la reluare.
- Boți: `two_store` (cel mai bun în R3), `queue_jumper` (ia mereu magazin), `bargain_hunter` (medie
  mare, dar fără magazin în 60% din jocurile cu adversari puternici). `champion` nu mai e tunat: R3 îl
  comasează în `two_store`.
