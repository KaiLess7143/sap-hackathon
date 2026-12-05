# SpiceRush — strategiile câștigătoare (sinteza cercetării)

Mecanica jocului e explicată în [00-CUM-FUNCTIONEAZA-JOCUL.md](00-CUM-FUNCTIONEAZA-JOCUL.md).
Detalii, dovezi și scripturi în documentele [01](01-auction-and-store-valuation.md)–[06](06-champion-ablation.md) și în [debate/](debate/).

## De unde vin cifrele

- 5 agenți de cercetare (licitație, preț/rating, contracte/scor, audit de cod + teste live, adversari/turneu), apoi 3 critici care au atacat concluziile, plus un integrator.
- Integratorul a construit **strategia „campion”**, care combină toate ideile, și a scos pe rând câte o componentă (**ablație**), pe **200 de jocuri per variantă, cu 20 de echipe** (formatul real).
- Simulatorul e validat față de codul Java (aceleași rezultate pe 24 de traseuri economice și 4 de licitație). Mecanicile cheie sunt verificate pe serverul real.
- **Limite:**
  - rivalii din simulări sunt arhetipuri inventate: naivi (playbot), mixți, „rechini” agresivi și copii ale strategiei noastre;
  - latența de rețea e modelată, nu măsurată;
  - ablațiile pe 100/200 de tick-uri și pe ZONE_PARALLEL au fost oprite înainte să se termine;
  - cifrele absolute depind de rivali, dar **semnul și ordinea de mărime** sunt robuste.

Rezultatul strategiei campion la 20 de echipe, T=50 (200 de jocuri pe câmp de adversari):

| câmp de adversari | net worth mediu | loc mediu | locul 1 | DNQ |
|---|---|---|---|---|
| mulți boți naivi | 287k | 1.11 | 89% | **0%** |
| mixt | 182k | 1.11 | 91% | **0%** |
| „rechini” (agresivi) | 160k | 1.50 | 84% | **0%** |
| jumătate din câmp ne copiază | 172k / 127k | 4.3 / 6.7 | 16% / 8% | **0%** |
| toți ne copiază | 133k | 10.7 | 4% | **0%** |

Etichete: **SAFE** = în reguli, documentat · **SAFE-P** = sigur, dar organizatorii îl pot repara ⇒ botul verifică la runtime · **NU** = legal pe hârtie, dar pierde bani sau arată urât la juriu · **DSQ-RISK** = poate aduce descalificare.

---

## Răspunsul la întrebarea „monopol în zonă mică sau zonă mare disputată?”

- **Valoarea unui magazin ≈ populația zonelor ÷ câte magazine deținute sunt în ele.** Un magazin singur într-o zonă de 290 (127k) bate unul într-o zonă de 450 împărțit cu un rival (~98k). Monopolul e și imun la războiul de prețuri.
- **Dar la ~20 de echipe toate magazinele se vând ⇒ monopolurile nu există.** S-au măsurat 0.00 magazine-monopol per joc la 16, 20 și 24 de echipe. Preferința explicită pentru monopol aduce doar +0.6…+4.9k.
- Ce contează la 20 de echipe: **magazinele care deservesc 2 zone** (~86k), apoi zonele mari (~44–49k). **Nu plăti orice pentru zona cea mai mare:** strategia „big-zone” a pierdut 29–70k.
- Monopolul devine important doar cu puține echipe active (≤ 6–8, sau multe ieșite din joc) și în jocuri lungi (≥ 200 de tick-uri).

---

## Cele 13 strategii, în ordinea importanței

### S1. Nu ieși niciodată fără magazin (anti-DNQ) — **SAFE, prioritatea #1**
- **De ce:** un singur DNQ în oricare din cele 3 runde te pune sub toate echipele normale. Cu 20 de echipe sunt 40 de sloturi pe 24 de magazine.
- **Regula** (cea din campion, cu 0% DNQ în toate câmpurile):
  - cât timp ai 0 magazine, numără rivalii care **n-au încă magazin** (toți, nu doar cei activi);
  - dacă `magazine_rămase_după_runda_asta < rivali_fără_magazin + 2`, intri în modul „securizare”: plafonul devine `max(răbdare, 0.65 × V)`;
  - în modul ăsta pui un **bid ferm**, nu snipe la limită.
- **Dovadă:**
  - fără regula asta, o lume în care toți sunt răbdători dă **28–35% DNQ**;
  - versiunea veche a campionului a avut 75% DNQ când toți jucătorii o copiau; cea nouă, 0%.
- **Atenție:** în prima rundă de licitație pune o marjă mare de timp (≥ 500 ms). Ceasul se calibrează prost la început (are o eroare de ~257 ms spre întârziere).

### S2. Preț ≈ (R + c)/2 ≈ 44, nu 33 — **SAFE-P (depinde de k)**
- **De ce:** profitul e `(p − c) × cerere(p)`. Maximul e la jumătatea distanței dintre cost și prețul de rezervare R.
- **Dovadă (20 de echipe):**

  | preț | vs. 44 |
  |---|---|
  | 33 | −31k … −60k |
  | 38 | −9k … −19k |
  | 42 | −1.5k … −3.6k |
  | 45 | −2k |
  | 50 | −12k … −18k |
- **Adaptiv:** R = k × media prețurilor de listă, iar k nu e în API. Estimează-l din vânzările reale când stocul nu e limitant.
- În ultimul tick: `(R + 18)/2 ≈ 42`, pentru că stocul rămas valorează doar 18.

### S3. Câștigă coada la furnizorii ieftini: listă + 1, trimis primul — **SAFE**
- **De ce:** coada se activează după preț descrescător, iar la preț egal după ordinea trimiterii. Furnizorii de 18 și 19 sunt disputați.
- **Regula:**
  - oferi listă + 1 la furnizorul ieftin, dar doar cât capacitatea lui liberă vizibilă e ≥ max(300, 2 × cantitatea ta); altfel treci la cel mai ieftin furnizor de 22–24 care are loc, la preț de listă;
  - trimiți contractele **imediat după evenimentul `tick`**;
  - un contract care stă în coadă îl anulezi imediat (primești 80% înapoi) și îl retrimiți la alt furnizor.
- **Dovadă:**
  - fără primă: **−35k … −41k**;
  - listă + 2: −2k … −4.5k;
  - fără să trimiți primul: −10.7k … −12.6k.
  - Criticul B avertizează: dacă toți pun +1, regula simplă pierde ~32k; regula de mai sus, cu prag de capacitate, a ieșit pe plus în toate cele 5 modele de rivali testate.

### S4. Ciclul de rambursare: anulezi fiecare contract la `endTick − 1` — **SAFE-P**
- **De ce:** refund-ul numără un tick în plus (vezi §4 din ghid). Ia 3 livrări, apoi anulează: primești 1.6 „livrări” de bani în loc de 1 livrare de marfă.
- **Efect:** costul pe unitate scade de la 1.25× la ~1.13× prețul de listă.
- **Fără goluri pe raft:** contractul de înlocuire îl trimiți cu un tick înainte să-l anulezi pe cel vechi.
- **Dovadă:**
  - fără ciclu: **−12.8k … −20.9k**;
  - verificat live: refund 106 pentru o livrare de 66;
  - manualul conține același exemplu, deci e documentat (bun și pentru pitch).
- **Gardă la runtime:** la primul cancel compară refund-ul primit cu `0.8 × 2 × cantitate × preț`. Dacă diferă (organizatorii au reparat formula), oprești ciclul și ții contractele până la capăt. Nu merită nici dacă penalizarea e ≥ 50% sau dacă durata maximă e < 3.
- Varianta „stai intenționat în coadă ca să iei refund mai mare” e **respinsă**: costul crește la 1.30× → 1.80×.

### S5. Cantitatea comandată = cererea prognozată × 1.03 — **SAFE**
- **De ce:** cererea se calculează exact din date publice (ratinguri, populații, prețul tău). Surplusul de pe raft valorează doar 18, iar ce depășește raftul se pierde.
- **Dovadă:**
  - să comanzi cât încape pe raft: **−119k**;
  - buffer 1.00: −0.7k; buffer 1.10: +0.3…+0.6k;
  - să lași 25% din capacitatea furnizorului liberă a costat 5–9.5k ⇒ folosește capacitatea vizibilă.

### S6. Contractele pleacă în secunda în care se termină licitația — **SAFE**
- **De ce:** nu există un eveniment pentru începutul PLAYING. Dacă aștepți primul `tick`, pierzi un tick de vânzări (verificat live).
- **Implementare:** imediat după ultimul eveniment de licitație CLOSED, polling ~20 ms la `/game/state` până vezi PLAYING, apoi trimiți. La 409 `WRONG_PHASE` faci retry scurt, cu limită.
- **Dovadă:** −2.6k … −5.2k dacă aștepți.

### S7. Scutul: preț foarte mare cât raftul e gol — **SAFE**
- **De ce:** la preț ≥ R nimeni nu vrea să cumpere ⇒ nu iei penalizarea de stockout de −0.04/tick. Tick 1 e întotdeauna gol.
- **Implementare:** setezi prețul-scut încă din AUCTION și treci la prețul normal în tick-ul în care sosește prima livrare. Prețul-scut trebuie să fie **mult peste orice R plauzibil** (ex. 10 × media prețurilor de listă), ca să funcționeze și dacă k nu e 3.
- **Dovadă:** fără scut, −1.6k … −2.5k (mic, dar gratis).

### S8. Evaluarea magazinelor din `zones[].storeIds` — **SAFE**
- **Formula:** `V = κ × Σ_zone populație × E[1/(1 + K_z)]`, unde K_z = rivali deja în zonă + probabilitatea ca un magazin încă nelicitat din zonă să fie luat. Se recalculează după fiecare rundă.
- Preferă magazinele multi-zonă. Cele 2 magazine ale tale le pui **în zone diferite** (altfel își iau clienți unul altuia).
- **Dovadă:**
  - „big-zone” (plătești mult pe zona cea mai mare): **−29k … −70k**;
  - selecția după valoare marginală e cea câștigătoare.

### S9. Al doilea magazin: răbdare + bid la ultimul moment — **SAFE**
- **De ce:** după ce ai primul magazin, rundele târzii sunt ieftine (mediana prețului în rundele 9+ e 1–2.5k la 8 echipe), iar rivalii nu văd bid-urile din ultimele ~250 ms.
- **Regula:**
  - plătești cel mult `0.6 × (V − valoarea alternativei de mai târziu)`, păstrând ~15k rezervă per slot;
  - bid-ul pleacă la `deadline − δ`, cu `δ = max(40 ms, latența p99 + 3σ eroarea de ceas + 20 ms)`, calibrat în LOBBY.
- **Dovadă:**
  - sniping agresiv mereu, la plafon: −3k … −37k;
  - bid incremental clasic: −0.9k … −6.7k;
  - „asigură tot devreme”: −14k contra boților naivi, dar +6k în câmpul mixt.
  - Concluzie: S1 pentru primul magazin, S9 pentru al doilea.
- **„Bid = balanța celui mai bogat rival + 1” e câștig sigur, dar costă ~100k.** Folosește-l doar ca plafon.

### S10. Rezervă de cash după licitație: ~25–30k pentru 2 magazine (T=50) — **SAFE**
- Peste ~20k pentru un magazin și ~30k pentru două, cash-ul nu mai limitează profitul. Sub 15k profitul scade brusc.
- Rezerva scalează cu lungimea jocului și cu durata maximă a contractelor ⇒ calculeaz-o, nu o hardcoda.

### S11. Final de joc: nimic semnat la tick ≥ N−1 — **SAFE**
- Contractele semnate la final valorează la scor 0.8× costul lor. Câștig mic (+0.4…+0.7k), dar gratuit.
- **Cere `playingTicks`**, care nu e în API ⇒ îl iei din configurație.

### S12. Informații despre rivali + apărare de „dumperi” — **SAFE**
- Reconstruiești prețurile rivalilor din Δvenit (leaderboard), ratinguri și populații. Detectezi magazinele moarte (fără stoc) și pe cei care vând la 0.
- **Cu un rival care vinde la 0 în zonă:**
  - pierzi 51–67% din profitul de duopol, iar să scazi și tu prețul nu ajută;
  - **rămâi la ~40**, nu-l urmări în jos;
  - în rundele 2–3, evită zonele cu astfel de vecini.
- Din runda 1 loghezi tot (licitații, prețuri reconstruite, cozi) ca să ajustezi strategia între runde.

### S13. Robustețe operațională — **SAFE, prioritatea #2**
- **Un singur bot pe cheie.** Două laptopuri sau consola web pe aceeași cheie își fură stream-ul reciproc.
- **Stream-ul:** reconectare cu backoff (≤ 12/min), refresh înainte de expirarea la 30 de minute, reconciliere din snapshot.
- **Scrieri idempotente:** după un timeout la `POST /contracts`, aștepți evenimentul `contracts` înainte de retry. Un retry orb = contract dublu plătit.
- **Stare salvată pe disc** (cancel-uri programate, estimări), ca botul să poată reporni după crash. Curățată la `GAME_RESET`.
- **Fișier de configurație** cu setările anunțate (`playingTicks`, durata maximă a contractelor, penalizarea, k), plus estimatori care le corectează din ce observi.
- Laptopul în priză, fără sleep (`caffeinate`), rețea de rezervă.

---

## NU face

| Tactică | De ce nu |
|---|---|
| Dumping la preț 1 ca să dobori ratingul unui rival | pierde bani la 50 de tick-uri, victima se apără ușor, arată urât la juriu (**NU**) |
| Magazin-„blocaj” (îl ții gol la preț ≥ R) / ocupi capacitatea furnizorilor fără să vinzi | arzi un slot sau cash; −71…−166k la hogging (**NU**) |
| Magazin-momeală la preț mare ca să ridici media zonei | −30…−41% (respins) |
| Bid-uri „de speriat” în ZONE_PARALLEL pe care știi că nu le onorezi | shill bidding (**aproape DSQ-RISK**) |
| Cheia Spectator ca sursă de decizii, nume cu litere care imită alte echipe | **DSQ-RISK** |
| Spam peste limitele de request-uri, retry-uri fără backoff | **DSQ-RISK** |
| `DELETE` pe contractele altora, probe pe `/admin` | **DSQ-RISK** |
| Coordonare cu alte echipe | **DSQ-RISK** |
| Hardcodarea hărții Default sau a setărilor (50, k=3, 66, 18) | harta și setările de concurs sunt necunoscute |
| Bid-uri „de test” în licitație | consumă cooldown-ul de 500 ms |

---

## Ce n-a fost terminat

- **Ablațiile pe jocuri de 100 și 200 de tick-uri și pe ZONE_PARALLEL** au fost oprite înainte de final. În jocuri lungi, după docs 01/02, contează mai mult: monopolul (+~30%), undercut-ul timpuriu și războiul de rating.
- **Tabelul final al criticului de licitație** (strategia „hybrid”) a rămas neterminat. Concluzia lui e acoperită de rezultatele campionului (S1 + S9).
- Rezultatele brute ale ablației: [scripts/champion/results/](scripts/champion/results/). Strategia campion e în [scripts/champion/champ.py](scripts/champion/champ.py).
- **Implementarea în botul real** (Go/Python din `bot/`) nu e făcută. Documentul ăsta e specificația ei. Conform CLAUDE.md §3, implementarea trece printr-un change OpenSpec.
