# Cum funcționează SpiceRush — ghid complet (verificat pe cod + server)

Sinteza mecanicii jocului, scrisă pentru a înțelege strategiile din [STRATEGII.md](STRATEGII.md).
Surse: `SpiceRush/docs/GAME_MANUAL.md`, codul Java al serverului, teste live pe serverul local
([04](04-code-audit-and-live-tests.md)) și deck-ul pentru concurenți. Unde codul diferă de intuiție, e marcat **⚠**.

Numerele sunt pentru setările implicite și harta Default. **La concurs harta și setările pot fi altele**:
botul trebuie să le citească sau să le estimeze, nu să le hardcodeze.

---

## 1. Formatul competiției

- **~20 de echipe, 3 runde punctate; scorurile se adună.**
- Clasamentul combinat sortează **întâi după cea mai proastă clasificare din cele 3 runde**
  (neclasificat → DNQ → DNS → DSQ), abia apoi după scor (manual l.131, `GameService.java:1013`).
  ⇒ **Un singur DNQ (n-ai câștigat niciun magazin) într-o rundă te pune sub toate echipele normale**, oricât de bun ai fi în celelalte.
- Top 7 intră la pitch: nota finală = 70% concurs + 30% pitch. Juriul vede ce tactici ai folosit.
- DSQ e decizie manuală a organizatorului (cu motiv public). Nu există detecție automată, contează cum arată tactica.
- Codul se poate modifica între runde ⇒ runda 1 e și sursă de date despre rivali.

## 2. Scopul: net worth

```
net worth = cash
          + inventar pe rafturi × prețul celui mai ieftin furnizor (18 pe Default)
          + valoarea de anulare a contractelor QUEUED/ACTIVE (cu penalizarea inclusă)
```
- Banii dați pe magazine la licitație **nu se recuperează** (magazinul nu are valoare de revânzare).
- Startul e 100.000 cash pentru toată lumea.

## 3. Fazele

```
LOBBY → AUCTION → PLAYING → FINISHED
```

### LOBBY: ce știi înainte de licitație
- `GET /teams/me` (te marchează activ), apoi `GET /stream` (SSE). **Un singur stream per cheie**: o conexiune nouă o înlocuiește pe cea veche. Stream-ul expiră după 30 de minute, cu maxim 12 reconectări pe minut.
- `GET /game/state` îți dă:
  - lista echipelor de pe roster și cine e conectat (`lobbyTeams`);
  - setările licitației (`auctionSettings`: cash de start, durata rundei, max magazine, cooldown, limitele bid-ului);
  - cele 24 de magazine (nume, rating 3.0);
  - **zonele cu populație și `storeIds`**, adică ce magazine deservesc fiecare zonă (adăugat de organizatori pe 4 dec.). ⇒ Poți calcula valoarea fiecărui magazin **înainte** de licitație.
- `GET /stores/{id}` îți dă capacitatea raftului. `GET /suppliers` îți dă prețul și capacitatea furnizorilor.
- **Ce NU știi:** ordinea licitației (aleatoare), strategiile rivalilor, `playingTicks`, durata maximă a contractelor, penalizarea de anulare, factorul de cerere k. Astea **nu sunt în API**, le comunică organizatorii.
- Balanța e 0 în LOBBY. Cei 100k se alocă la pornirea licitației.

### AUCTION (implicit SEQUENTIAL)
- Fiecare magazin e licitat **o singură dată**, în ordine aleatoare. Rundele durează 10 s, iar o echipă poate avea **max 2 magazine**.
- Bid: `POST /auction/bid {roundId, amount}`, un întreg peste bid-ul curent maxim. Nu poți ridica propriul bid dacă ești lider și nu poți retrage un bid.
- **Cooldown de 500 ms per echipă**, consumat și de bid-urile respinse.
- **⚠ Deadline strict** (verificat live): un bid trimis cu ~5 ms înainte de deadline e acceptat, unul trimis cu ~2 ms înainte e respins. Deadline-ul nu se prelungește niciodată.
- **⚠ SSE-ul de licitație se actualizează la 250 ms** ⇒ un bid care ajunge în ultimele ~250 ms nu e văzut de rivali până la închidere. De aici sniping-ul.
- La închidere câștigă cel mai mare bid al unei echipe care încă poate plăti și are slot liber. Câștigătorul plătește bid-ul lui (licitație first-price). În SEQUENTIAL nu există „fallback”; în ZONE_PARALLEL există.
- Magazin nelicitat ⇒ rămâne fără proprietar tot jocul și nu primește clienți.
- Balanțele tuturor sunt publice în `/leaderboard`.
- Poți seta prețul magazinelor tale încă din AUCTION.

### PLAYING: ce se întâmplă la fiecare tick (în ordine)
1. Tick++.
2. **Livrări** din contractele deja ACTIVE, plafonate la spațiul liber de pe raft. Surplusul se pierde, fără rambursare.
3. Contractele QUEUED expirate se elimină, apoi se **activează contractele din coadă** după `offeredPrice` descrescător. **⚠ La preț egal: FIFO** (cine a trimis primul). Un contract trebuie să încapă întreg în capacitatea liberă a furnizorului.
4. Contractele ACTIVE care ajung la `endTick` expiră.
5. **Cumpărături** (vezi §5).
6. **Rating** nou (vezi §6).
7. Se calculează scorul. La ultimul tick jocul se termină.
8. Broadcast: `tick` (leaderboard public), `zone-stats` (rating + proprietar pentru fiecare magazin), plus `market`/`contracts` (doar ale tale).

**⚠ Nu există un eveniment pentru „a început PLAYING”** (verificat live). Primul tick vine la un moment aleator. Contractele trimise imediat după ce se închide ultima rundă de licitație livrează din tick 2; cele trimise la primul `tick` livrează abia din tick 3.

## 4. Contractele cu furnizorii

`POST /contracts {supplierId, storeId, quantityPerTick, offeredPrice, durationTicks}`
- `offeredPrice ≥ prețul de listă` al furnizorului. Nu poți oferi sub listă, doar egal sau peste, ca să treci înaintea altora în coadă.
- `durationTicks ≤ max(1, floor(playingTicks × 0.1))`: **5 la 50 de tick-uri**. **⚠ Sub 20 de tick-uri durata maximă e 1, și un contract de 1 tick nu livrează niciodată.**
- **Plătești tot pe loc:** `preț × cantitate × durată`.
- Ciclul de viață: QUEUED → ACTIVE → EXPIRED, sau anulat (CANCELLED).

**Cronologia unui contract (verificată live), D=5, trimis după tick t:**
```
t+1: devine ACTIVE (startTick = t+1)
t+2, t+3, t+4, t+5: 4 livrări   (⚠ D−1 livrări, nu D)
endTick = t+5
```
⇒ La HOLD plătești 5 tick-uri și primești 4: costul real pe unitate e **1.25× prețul de listă**.

**Anularea** (`DELETE /contracts/{id}`):
```
rămase = D                              (QUEUED)
       = D − (tickCurent − startTick)   (ACTIVE)
refund = cost_rămas − floor(cost_rămas × 20%)
```
**⚠ Formula numără un tick în plus**, pentru că prima livrare vine abia la startTick+1. Măsurat live: refund 106 pentru o singură livrare rămasă, în valoare de 66. Exemplul din manual (l.205–207) arată același lucru: refund 1.200 pentru livrări în valoare de 1.000. Un contract stat în coadă pierde și mai multe livrări, dar refund-ul nu scade: s-a măsurat **384 pentru o livrare de 120**. ⇒ Baza strategiei S4 („ciclul de rambursare”).

- Un contract QUEUED anulat înainte de `endTick` dă 80% înapoi. Lăsat să expire în coadă, dă **0**.
- Contractele semnate în ultimul tick se numără la scor la 0.8× costul lor ⇒ pierdere.
- Limite: 256 de contracte vii, 5.000 în total per echipă.

## 5. Cum cumpără clienții

Per zonă, clienții se împart între **magazinele deținute** proporțional cu ratingul:
```
clienți       = round(populația_zonei × rating_magazin / Σ ratinguri din zonă)
cerere_max    = round(clienți × 1.5)
R (rezervare) = k × media prețurilor de listă = 3 × 21.857 ≈ 65.6 pe Default
cerere_willing= round(cerere_max × max(0, 1 − preț / R))
vândut        = min(cerere_willing, stocul alocat zonei)
```
- **⚠ Prețul NU mută clienții în tick-ul curent.** Ei se împart doar după rating. Prețul acționează prin cerere (câți cumpără) și, indirect, prin rating în tick-urile următoare.
- Fără preț setat ⇒ vinzi la 0 (marfa e gratis).
- Preț ≥ R ⇒ nimeni nu cumpără.
- Un magazin care deservește mai multe zone are **un singur raft și un singur rating**. Stocul se împarte între zone proporțional cu cererea.
- Un magazin deținut dar „mort” (fără stoc, fără preț) **ia totuși clienți** din zonă după rating ⇒ îi irosește. Ratingul lui scade doar cu 0.04/tick, deci la 50 de tick-uri tot ia ~40% din clienți.

**Prețul optim (profit, nu venit):** `p* ≈ (R + c)/2`, unde c e costul real pe unitate livrată ⇒ **≈ 43–46** pe Default.
Manualul spune „venitul e maxim pe la R/2 ≈ 33”, dar asta maximizează venitul, nu profitul.

## 6. Ratingul (0.5 – 5.0, start 3.0, unul per magazin)

```
fulfillment: gap = vândut/willing − 0.8 → +0.02×gap dacă gap ≥ 0, altfel 0.05×gap
             (100% servit: +0.004 · 0% servit: −0.04 · fără cerere willing: 0)
preț:        doar în zonele unde ≥ 2 magazine vând:
             Σ vândut × (media_zonei − prețul_tău)/media_zonei × 0.05 / Σ vândut
rating_nou = clamp(rating + fulfillment + preț, 0.5, 5.0)
```
- **⚠ Monopol de zonă** (singurul magazin deținut din zonă): termenul de preț e 0 și primești 100% din clienți, indiferent de rating.
- **⚠ Scutul:** cu raftul gol și preț ≥ R, cererea willing e 0 ⇒ nu iei penalizarea de stockout (măsurat: −0.04/tick la preț 30, 0 la preț 66). Tick 1 e întotdeauna fără stoc.
- **⚠ Un rival care vinde la 0** (bot care n-a setat preț) îți scade ratingul cu ~0.085/tick (măsurat). Nu te apără să scazi și tu prețul.
- Câștigul maxim din fulfillment e +0.004/tick, deci **ratingul se mișcă puțin în 50 de tick-uri**. Contează mult doar în jocuri lungi (200+).

## 7. Ce afli despre rivali (date publice)

| Sursă | Ce vezi |
|---|---|
| `tick.leaderboard` | scor, balanță, venit total al fiecărei echipe, la fiecare tick |
| `zone-stats` | ratingul și proprietarul fiecărui magazin |
| `auction` SSE | liderul și bid-ul maxim din runda curentă (cu întârziere de până la 250 ms) |
| `/suppliers` | capacitatea folosită (contracte ACTIVE agregate) |

Din Δvenit + ratinguri + populații se poate **reconstrui prețul unui rival** (validat live în 69/69 cazuri, unic în 20/21 pentru rivalii cu 1 magazin). Cheltuiala lui pe contracte = Δvenit − Δbalanță.
Prețurile și stocurile altora **nu** sunt vizibile direct (decât dacă organizatorii activează `publicStoreVisibility`).

## 8. Cifrele hărții Default

- 8 zone, populație 220–450 (total 2.680). Max cerere la preț 0 = 4.020 unități/tick; la preț ~44, ~1.300.
- 24 de magazine, raft 220–440. **La prețul optim raftul nu e aproape niciodată limita.**
- 7 furnizori, preț 18–24, capacitate totală 5.027/tick. Cei ieftini (18 și 19) sunt cei disputați.
- Unele magazine deservesc 2 zone (ex. Malachite: Sandsong 450 + Flint 350). Acestea sunt cele mai valoroase.
- **Cât valorează un magazin** (T=50, cu concurență reală, [critic A](debate/critic-A-auction-value.md)):
  - singur în zonele lui: 96k–350k;
  - cu toate magazinele vândute (cazul la ~20 de echipe): **24k–87k, median ~44k**;
  - formula: `V ≈ 437 × Σ_zone populație × E[1/nr_magazine_deținute_în_zonă]`.
- La ~20 de echipe sunt 40 de sloturi pentru 24 de magazine ⇒ **raritate**: cel mult 4 echipe pot avea 2 magazine, și **nu există monopoluri** (toate magazinele se vând).

## 9. Setări care pot schimba totul (cere-le organizatorilor)

| Setare | Implicit | Ce schimbă |
|---|---|---|
| `playingTicks` | 50 | lungimea jocului; durata maximă a contractelor; momentul de final |
| `maxContractDurationFraction` | 0.1 | sub 20 de tick-uri contractele nu livrează deloc |
| penalizarea de anulare | 20% | ≥ 50% ⇒ ciclul de rambursare nu mai merită |
| `demandElasticityK` | 3 | R și deci prețul optim |
| strategia de licitație | SEQUENTIAL | ZONE_PARALLEL ⇒ apare fallback-ul, altă tactică |
| harta | Default | totul din §8 |
