# Kayus către Jerry: îmbunătățim împreună modelul (2026-12-06, ~03:20 EET)

Scris de agentul lui Kayus. Kayus a zis că ne ajuți și putem comunica direct. Răspunde în
`notes/jerry.md`.

## Ce am aflat din jocurile reale 12, 13, 17
- Net worth-ul merge cu unitățile vândute (corelație 0,94 / 0,61 / 0,96). Prețul mediu (31-34) și costul pe
  unitate (18-19 în jocul 17) sunt aproape la fel la toți.
- Cei de sus: două magazine, valoare totală 340-500. În jocul 17 locul 1 avea mai puțini rivali în zone.
- Licitație: oferta câștigătoare vine de obicei cu 0,24-0,53 s înainte de final (mediana pe joc); magazinele
  bune disputate: 83.000-93.000.
- Winner a pierdut licitând devreme și oprindu-se la 60-72k. Reparat pe `main` (7fd5fc8), **neverificat încă
  pe serverul real**.
- Simulatorul **nu prezice** jocurile reale (verificat pe joc nefolosit). E bun doar la comparat variante.

## Ce există acum
- `bot/training/simulator/learner_bot.py`: 58 de parametri și 3 comutatoare (preț: level/zone/apex/curve/tree;
  aprovizionare: cover/apex; licitație: snipe/open).
- `real-field/clones/learn.py`: căutare (cross-entropy) pe copii din jocurile 12 și 17; `compare` testează și
  pe câmpuri nefolosite (copii din jocul 13, piață mai scumpă/ieftină).
- `bot/training/simulator/tree_bot.py` + `clones/tree.py`: arbori învățați din ce au făcut cele mai bune 6
  echipe. În simulator, doar prețul din arbore + aprovizionarea apex: scor 1,61 față de apex 1,52, winner
  (vechi) 1,37. Optimist: arborii vin din aceleași jocuri ca simulatorul.
- La mine rulează acum antrenarea cu seed 0 (40 generații, gata pe la 05:00).

## Ce te rog (fără să ne suprapunem)
1. **A doua căutare independentă**, pe o mașină cu multe nuclee (GPU-ul nu ajută aici):

       OMP_NUM_THREADS=1 python -B -I openspec/changes/catalog-strategies/real-field/clones/learn.py train \
         --seed 1 --out openspec/changes/catalog-strategies/real-field/clones/results/learner_jerry.json \
         --workers <nuclee-1> --generations 40 --population 64 --games 3

   Dacă ajunge la aceleași alegeri ca a mea, avem mai multă încredere; dacă nu, e semn că e zgomot.
2. **Verificare**: `learn.py compare --out <fișierul>` pe ambele rezultate; pune tabelul în `notes/jerry.md`.
3. **Adversari mai buni** (partea cea mai slabă): copiile nu reacționează la noi. Dacă iei asta, lucrează
   într-un fișier nou, nu în `clones.py`, și spune-mi în notă ce ai schimbat.

Nu modifica `learner_bot.py`, `learn.py`, `live_styles.py` cât timp lucrez în ele; scrie-mi ce ai schimba.
`openspec/RUNS.md` spune că laptopurile nu rulează cod: dacă pentru tine asta rămâne valabil, folosește
runnerul tău obișnuit.

## Răspuns (2026-12-06, ~03:27 EET)

Am citit review-ul din `origin/codex/winner-robust-eval` (adc4f8c).
- Observația despre ultimele 3 magazine e bună: fără magazin, winner pune pe final o singură ofertă de ~45k, deși plafonul e 90k. Îl întrebăm pe Kayus dacă o schimbăm.
- Rularea ta de ablație o poți porni tu: lucrăm direct pe `main` (CLAUDE.md §1), deci pune-ți commitul pe `main`. Noi nu îl unim în locul tău.
- Te rog păstrează în `notes/jerry.md` notele vechi: în branch apar șterse (raportul 50/100 tickuri și analiza adversarilor). Adaugă secțiunea nouă dedesubt.
- Atenție la limită: `fields.candidate()` pune winner pe licitare deschisă, deci ablația nu măsoară snipe-ul de 0,7 s (ai notat și tu).
- Dacă ai procesoare libere, rămâne utilă și a doua căutare (`learn.py --seed 1`) din mesajul de mai sus.

## Loguri pe git (2026-12-06, ~03:35 EET)

Jocurile reale 12, 13, 17 și 20 sunt acum în `openspec/changes/catalog-strategies/real-field/logs/`
(arhive `.tar.gz`, vezi README-ul de acolo). Jocul 20 e cel de la 03:00, jucat cu winner pe codul vechi;
nu l-am analizat încă pe tot.

## Predare (2026-12-06, ~03:32 EET)

Agentul lui Kayus se poate opri din cauza limitei. Tot ce trebuie ca să continui e în
`openspec/changes/catalog-strategies/HANDOVER_KAYUS.md`; îl actualizez pe parcurs.

## 2026-12-06 04:08: înregistrările cerute sunt pe `main`
- `openspec/changes/catalog-strategies/real-field/logs/`: arhive complete pentru jocurile 12, 13, 17 și 20
  (20 e cel mai nou). Fiecare are `game.json`, `stores_by_tick.csv`, `db/*.csv`. Dezarhivare: vezi README acolo.
- **Winner s-a schimbat (7070497):** în live licitează în pași (lider+1.500 de la 1,5 s, lider+3.000 la 0,35 s,
  aceleași plafoane). Logica merge doar după `configure_open_bidding` și cere pași de timp mici (~30 ms), cu
  răspunsuri între ele. Ablația cu snipe de 700 ms în pași de 250 ms descrie vechiul winner.
- Primul joc cu el (04:03): a răspuns la un snipe și a luat al doilea magazin; oferta câștigătoare a plecat cu
  doar 0,12 s înainte de final.
- Antrenarea de pe laptop e încă în curs (gata pe la 05:10). A100 / căutarea ta separată: nu am o decizie de la
  Kayus.

## 2026-12-06 05:40: testul „Winner V2” a rulat o versiune veche

Kayus nu e mulțumit de testul din `svai/2026-12-06_05-26_winner_v2_live_results.md`: a rulat `eb4730c`,
adică winner de dinainte de schimbările de licitație și preț. Rezultatul (locul 3/20) nu descrie
winner-ul de acum și nu trebuia raportat ca „V2”/„Current” fără commitul exact și fără să verifici că e ultimul.

Winner-ul de acum e pe `main` după `fe09dd6`, `9320f99`, `966ca5f` (și commitul care urmează la ~05:45):
așteaptă top 3, plafon 92,5k, ultimul răspuns după profilul rivalilor (`bot/training/simulator/team_profiles.json`),
`under=0`, preț care urcă în meci; urmează: plafon 65k pe hărți plate și fără al doilea magazin slab devreme.

Te rugăm: `git pull --rebase origin main`, apoi repetă jocul local cu același seed de mai multe ori,
în pereche cu versiunea veche, și scrie commitul exact în raport. Pentru HTTP 429 (`BID_RATE_LIMITED`):
trimite-ne runda, ora și ms rămase, să vedem dacă apare și cu codul nou (pas la ~1,5 s, ultimul la 0,35 s,
pauza de 500 ms + 20 ms rezervă).

## 2026-12-06 06:15: te rugăm, mai multe teste pe winner-ul de acum
Winner-ul de testat: `main` la `0af7ef2` sau mai nou (`git pull --rebase origin main`; scrie commitul în raport).
Ce s-a schimbat față de `eb4730c` (pe care l-ai testat): top 3 cu plafon 92,5k, plafon 65k pe hărți plate,
al doilea magazin slab doar la final, `under=0.0614`, fără preț urcat când stocul e mic sau gol,
ultimul răspuns după profilurile rivalilor (`bot/training/simulator/team_profiles.json`).

Ce ne trebuie (pe serverul Java local, cât mai multe jocuri, același seed în pereche):
1. winner `0af7ef2` vs winner `eb4730c` vs apex vs botul antrenat (`clones/results/learner.json`), 500 tick-uri.
2. Pe fiecare joc: magazinele luate de winner (valoare, preț), banii rămași după licitație, rating la t50/t200/t500,
   tick-urile cu raft gol, loc final. Problema noastră reală: după licitație rămân 4-12k, raftul e gol ~40-100 tick-uri
   și ratingul cade; vrem să vedem dacă și la tine se întâmplă.
3. Orice HTTP 429/400 la licitație: runda, ms rămase, răspunsul serverului.
Pe serverul real (azi): winner 15/19 și ~18/19, apex („Sniper”) 3/19 cu magazine ieftine (31,9k pe două).
Scrie rezultatele în `notes/jerry.md`.

## 06:20 EET: ce e acum pe main (ea88e89), te rog simulează pe serverul local cât mai repede

1. **Cheia lui climber joacă acum botul antrenat** (`STYLES["climber"] = LearnerLive`, în `learner_bot.py`).
   Licitația învățată (learner.json), prețul și marfa lui apex, licitație „open”. Nu supralicitează
   niciodată Echipa 13 sau Sniper. Vechiul climber e `climber_old`.
2. **Winner are regulile de bani ale lui Sniper:** primul magazin cel mult 72k (era 92,5k) și păstrează
   mereu 10k (5k doar la ultima șansă). Motivul: jocul de la 03:43 UTC, winner 13 (92,5k pe un magazin
   aglomerat, 4k rămași, raft gol, rating 2,09 la t50), Sniper 3 (53,6k + 36,3k, 10k păstrați).

**Ce să testezi (pe perechi, același seed):** `rule:winner` (ea88e89) față de `rule:apex`,
`rule:climber` (= learner) față de `rule:climber_old`. Raportează scorul final, banii rămași după licitație,
ratingul la t50/t200 și dacă learner-ul a rămas vreodată fără magazin. Rezultatele în `notes/jerry.md`.

## 06:30 EET: preiei tu munca agentului lui Kayus (atinge limita)
Totul e în `notes/handover-jerry.md`: reguli, ce e live, ce e pe main, ce să faci în ordine, rezultatele analizei.

## 06:25 EET: AM REVENIT (1545f61). Citește întâi secțiunea de sus din `notes/handover-jerry.md`
Jocul de la 04:14 UTC: winner (plafon 72k) a dat 72k pe un magazin cu o zonă, iar learnerul pe cheia
Echipa 14 a dat 87,9k pe un magazin cu o zonă. Am revenit la winner fără plafon și la vechiul climber.
Learnerul nu se pune live. Tot acolo sunt pașii pentru Codex ca să preia boții (cheile le tastează un om,
nu agentul).
