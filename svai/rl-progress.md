# SpiceRush RL — jurnal de lucru

Actualizat: 2026-12-05, ora locală Europe/Bucharest. Ramura de lucru și jurnal: `sv_commits`.

## Actualizare 16:07 — două meciuri live și stres

Preantrenarea v6, al doilea meci oficial cu 20 de echipe, turneul cu un
roster apropiat de cel live și noul finetuning PPO pentru acest roster sunt
descrise în `svai/2026-12-05_16-07_update.md`. În rosterul competitiv,
`MultiSupplier` a depășit RL (95.097 față de 84.733 pe 50 seeduri); ambele
s-au calificat 50/50. Strategia directă rămâne finalist important.

## Actualizare 16:02 — PPO și meci oficial cu 20 de echipe

Rezultatele celor 60 de updateuri PPO, turneul cu 100 de seeduri noi,
primul meci local oficial cu 20 de echipe și statusul lui Patrick sunt în
`svai/2026-12-05_16-02_update.md`. RL update 40 are 178.340 mean net worth
și 100/100 calificări în simulator, dar numai 92.862 într-un meci live
foarte competitiv; acesta este un singur meci și nu un verdict final.

## Actualizare 15:54 — primul model de 20 de jucători

Detaliile schimbării de format V5, migrarea checkpointului V4, testele și
primele rezultate de 20 de jucători sunt în fișierul datat
`svai/2026-12-05_15-54_update.md`. Holdoutul de 50 de seeduri este complet:
RL transferat 174.202 și 50/50 calificări, `MultiSupplier` 166.934 și
50/50. Finetuningul PPO rulează; această comparație încă nu include
checkpointurile sale.

## Actualizare 15:44 — corecție numerică și 20 de jucători

Am documentat eroarea de scară a penalizării, rezultatele checkpointurilor
PPO 20/40/60 și planul pentru 20 de jucători în fișierul datat
`svai/2026-12-05_15-44_update.md`. Corecția este și în fișierele datate
anterioare, pentru ca valorile greșite să nu rămână ambigue.

## Actualizare 15:37 — fișiere datate și calificarea 50/50

La cererea utilizatorului, fiecare update nou primește un fișier separat cu
data și ora în nume. Indexul este `svai/INDEX.md`; detaliile, diagnosticul
seedului fără magazin, turneul 50/50 și noul run PPO sunt în
`svai/2026-12-05_15-37_update.md`. Fișierele sunt comise și publicate pe
branchul `sv_commits`, cu link direct transmis după push.

## Actualizare 15:29 — magazin obligatoriu și răspunsul lui Patrick

Utilizatorul a precizat regula de selecție: **fără magazin, agentul nu poate
juca runda**. Simulatorul marca deja lipsa magazinului `DNQ`/`DNS`, însă
recompensa PPO era doar variația valorii contului; un agent pasiv putea păstra
100.000 și părea acceptabil. Am adăugat inițial o penalizare de `3,0` unități de
recompensă la ieșirea din licitație fără magazin. La 15:44 am corectat-o la
`300,0`: deoarece recompensa este împărțită la 1.000, aceasta este
echivalentul a 300.000 în scara scorului. Clasamentul din evaluator ordonează întâi calificarea,
apoi net worth. Scorul brut și numărul calificărilor se raportează în continuare
separat. Testul nou verifică penalizarea; toate cele 30 de teste Python trec.
Runul PPO deja pornit înainte de modificare folosește vechea recompensă;
checkpointurile lui vor fi comparate separat, iar următorul run folosește
recompensa nouă.

Am modificat `MultiSupplier`: la licitație folosește fallbackul lui
`AdaptiveBot` și la joc comandă câte maximum 35 unități de la trei furnizori
per magazin. În turneul preliminar de 20 seeduri (`20261500`–`20261519`),
zece jucători și rotația locului, `AdaptiveBot` a obținut **212.421**,
rang **1,55/10**, 20/20 calificări, iar `MultiSupplier` **212.056**,
rang **1,55/10**, 20/20. Acesta e un candidat cu stil distinct; urmează
50 de seeduri noi și verificarea pe serverul real.

Patrick a publicat commitul
[`33149fd`](https://github.com/KaiLess7143/sap-hackathon/commit/33149fd752ac09b83e46cfd443c10d760b212b80)
cu adaptor HTTP/SSE și teste pentru boții de simulare pe serverul oficial.
Am integrat adaptorul și cele două teste ale lui Patrick în `sv_commits`;
toate cele **32** de teste Python trec. Testele folosesc un client fals și
verifică maparea ID-urilor și cererile HTTP; nu sunt încă un meci real.

## Actualizare 15:09 — memorie și corecția evaluării

Am dezvoltat observația v3 pe `feat/rl-rival-memory` și am integrat-o în
`sv_commits`, unde utilizatorul a cerut jurnalul. Am implementat: ofertă maximă văzută la fiecare
poll de licitație, statistici pentru rivali în ordine fixă după team ID,
sold, schimbarea soldului, venit total și media capacității folosite de fiecare
furnizor în ultimele cinci tickuri. Datele private ale contractelor rivale nu
intră în observație. Checkpointurile v2 sunt incompatibile cu v3 și rămân
separate. Cele 27 de teste Python trec.

Patrick a răspuns în
[comentariul lui](https://github.com/KaiLess7143/sap-hackathon/commit/eb5b2e2f6dc6c2c442186dd8b22ec91932406b09#commitcomment-213549931):
learnerul acționa primul la contracte, ceea ce îi dădea prioritate la
ofertele egale. Am amestecat ordinea la fiecare tick atât în antrenare, cât
și în comparație, și am tratat rangul la egalitate conservator. Pe aceleași
50 seeduri contra a trei StrongBot, v2 a scăzut de la 230.093 la **159.618**
mean net worth, rang **1,74/4**, 49/50 calificări. Baseline-ul StrongBot a
obținut 111.349, rang 2,54/4, 43/50. Am trimis
[răspunsul nostru](https://github.com/KaiLess7143/sap-hackathon/commit/eb5b2e2f6dc6c2c442186dd8b22ec91932406b09#commitcomment-213550041)
și i-am cerut lui Patrick adaptorul pentru serverul oficial.

Preantrenarea v3 (500 demonstrații, 50 epoci, seed 20261210) s-a terminat;
checkpoint: `bot/training/checkpoints/expert_pretrain_v3_memory.pt`.
Comparația corectată pe seedurile `20261230`–`20261279` s-a terminat:

| Candidat | Mean net worth | Rang mediu | Calificat |
| --- | ---: | ---: | ---: |
| RL v2 fără memorie | **159.618** | **1,74/4** | **49/50** |
| RL v2 după self-play, update 99 | 155.912 | 1,80/4 | 47/50 |
| RL v3 cu memorie, doar imitare | 112.813 | 2,60/4 | 48/50 |
| Expert discret | 129.437 | 2,34/4 | 43/50 |
| StrongBot direct | 111.349 | 2,54/4 | 43/50 |

Concluzie: v2 rămâne cel mai bun dintre acești candidați. Memoria publică
este implementată și verificată, dar **nu a îmbunătățit** încă politica după
imitare; modelul v3 are nevoie de antrenare suplimentară și evaluare contra
adversarilor variați înainte de orice selecție. Self-play din v2 nu a depășit
v2 pe acest holdout. Rezultatul cu trei StrongBot identici nu înlocuiește
testul cu adversari eterogeni.

Planul detaliat pentru mai mulți agenți este în `svai/plan-antrenare-agenti.md`.

## Actualizare 15:14 — minimum zece jucători

Utilizatorul a cerut ca toate simulările strategice de acum înainte să aibă
minimum zece jucători. Evaluatorul respinge mai puțin de nouă adversari și
folosește implicit nouă stiluri amestecate: 2 StrongBot, high bidder, price
cutter, supplier hoarder, multi-supplier, style switcher, sloppy bidder și o
euristică. Candidatul ocupă pe rând fiecare dintre cele 10 locuri. Am extins memoria de la șapte la
15 rivali, deci observația este versiunea 4 și checkpointurile v3 trebuie
reantrenate pentru intrarea nouă. Am adăugat o configurație cu nouă adversari
pentru demonstrații și pentru PPO. Rezultatele mai sus sunt istorice, din
lobby de patru, și nu le compar direct cu următorul tabel.

Am rulat un smoke test pentru cele șapte stiluri pe cinci seeduri cu zece
jucători și testul automat le verifică pe un seed: toate termină jocul și
scorurile diferă. High bidder cheltuiește adesea prea mult la licitație;
acesta este un stres util, nu o strategie finală. Primele 500 de demonstrații
pentru v4 (trei StrongBot și șase euristici ca rivali, zece jucători total)
au avut mean net worth 137.877. Asta este media expertului din datele de
antrenare, nu rezultatul modelului v4 pe holdout.
Preantrenarea v4 s-a terminat după 50 de epoci; lossul de imitare a ajuns la
0,2539. Checkpointul este
`bot/training/checkpoints/expert_pretrain_v4_ten.pt`. Evaluarea de 50 de
seeduri cu lobby de zece jucători este în curs. Un loss mic arată că modelul
imită deciziile expertului din date, nu că obține un scor bun în jocuri noi.

Evaluarea v4 pe 50 seeduri noi (`20261260`–`20261309`) cu zece jucători,
locul candidatului rotit și adversari amestecați: RL v4 **86.185**, rang
**5,70/10**, 21/50 calificări; expertul discret vechi **88.664**, rang
5,48/10, 21/50; StrongBot direct **82.132**, rang 6,24/10, 21/50. Am încercat
un fallback spre magazine cu o zonă: expertul direct a ajuns la 50/50
calificări, dar numai 76.556 net worth. Explicația probabilă este că 225 de
unități/tick plătite înainte de livrare sunt prea multe pentru cererea unui
magazin cu o singură zonă.

Am rulat `python -m bot.training.sweep_ten --episodes 12 --seed 20261300`,
48 combinații de preț/cantitate/plafon de licitație, toate cu zece jucători.
Combinația cu cel mai bun scor dintre cele care s-au calificat 12/12:
`AdaptiveBot(price=44, quantity=100, multi_bid_cap=30000,
single_bid_cap=2000)`: mean net worth **205.768**, rang **1,42/10**.
Acesta este un rezultat de căutare pe 12 seeduri, deci există risc de
supraadaptare. Urmează confirmarea pe 50 de seeduri noi și imitarea variantei
discrete a acestui expert.

Confirmarea pe alte 50 seeduri (`20261350`–`20261399`), zece jucători și
rotația locului candidatului: AdaptiveBot **214.061**, rang **1,52/10**,
50/50 calificări; RL v4 **95.510**, rang 5,46/10, 13/50; StrongBot direct
**100.265**, rang 5,34/10, 13/50. Am schimbat apoi expertul discret să
comande aproximativ 100 unități/tick și să plafoneze magazinul cu o zonă la
2.000. Evaluat separat pe aceiași 50 seeduri, expertul discret nou a obținut
**214.306**, rang **1,46/10**, 50/50. Aceasta confirmă că regulile noi pot fi
reprezentate în acțiunile discrete ale rețelei. Preantrenarea v5 pornește din
700 demonstrații ale acestei reguli și 60 de epoci, cu checkpoint separat.
Generatorul poate distribui cei trei StrongBot și cele șase euristici aleator
pe locurile adversarilor cu `game.shuffle_demonstration_rivals: true`. Astfel
modelul nu poate memora că un anumit team ID are mereu același stil. Runul v5
folosește implicit `false` ca să fie reproductibil; efectul randomizării va fi
verificat separat în v6.

Runul v5 a terminat 700 de jocuri de demonstrație cu mean net worth 189.929
și 60 de epoci de imitare (loss final 0,1591). Checkpointul este
`bot/training/checkpoints/expert_pretrain_v5_ten.pt`. Pe holdoutul de 50
seeduri `20261350`–`20261399`, lobby de zece și locul candidatului rotit:

| Candidat | Mean net worth | Rang mediu | Calificat |
| --- | ---: | ---: | ---: |
| RL v5, doar imitare | **168.951** | **1,62/10** | **50/50** |
| AdaptiveBot direct | 214.061 | 1,52/10 | 50/50 |
| Expert discret nou | 214.306 | 1,46/10 | 50/50 |

V5 este un progres substanțial față de v4 (95.510 și 13/50 pe același
holdout), dar încă sub regulile pe care le imită. Urmează PPO din v5 în liga
de zece jucători și selectarea checkpointului după un set nou de seeduri.

Verificare Patrick la 15:21: ramura este tot la `eb5b2e2`; nu a apărut un
comentariu după răspunsul nostru `213550041`.

## Obiectiv

Construim o strategie cu scor și clasament cât mai bune în jocul real.
Antrenez și evaluez politici RL pe GPU, le compar cu strategii deterministe
puternice și păstrez în botul de concurs numai o variantă validată.

## Cum citesc rezultatele

O politică poate părea bună din două motive diferite: joacă bine sau joacă
împotriva unor adversari slabi. De aceea folosesc aceleași seeduri pentru
candidați: seedul fixează ordinea licitațiilor și alegerile euristicilor.
`Mean net worth` măsoară banii, stocul și valoarea contractelor rămase conform
regulilor jocului. Rangul arată poziția relativă, iar calificarea arată dacă
rezultatul este eligibil. Un rang bun singur poate ascunde un scor slab.

Preantrenarea din demonstrații îi arată rețelei ce ar face un expert:
licitează pentru magazine care deservesc două zone, pune preț, cumpără stoc
și reînnoiește contractele. PPO încearcă apoi să îmbunătățească deciziile din
recompensa finală. Prima încercare PPO a degradat modelul: criticul pornea
neantrenat și eroarea lui mare afecta encoderul comun. Am separat gradientul
criticului de encoder și compar fiecare checkpoint pe date de evaluare.

Memoria propusă de Patrick este un rezumat al faptelor publice observate:
ofertele rivale, banii și veniturile de pe leaderboard, plus capacitatea
folosită la furnizori în ultimele tickuri. Aceasta îi poate permite modelului
să distingă un rival agresiv de unul conservator. Nu voi include contractele
private ale altor echipe. Schimbarea intrării cere reantrenare, fiindcă
greutățile vechi așteaptă alt număr de caracteristici.

## Pași de lucru

1. Verific ramura lui Andrei și regulile serverului oficial.
2. Rulez teste de fidelitate pentru simulator și teste pentru PPO.
3. Antrenez mai multe variante, păstrând checkpointurile separat.
4. Compar variantele pe aceleași seeduri, inclusiv cu un rival puternic.
5. Validez un candidat într-un meci pe serverul oficial înainte de portarea în botul Go.
6. Notez rezultatele aici și fac commit/push la aproximativ 10 minute de lucru.

## Ce am făcut

- Am integrat `fix/real-game-simulator` în ramura RL și am păstrat harta
  oficială inclusă în proiect. Commitul meu: `4901285`.
- Am confirmat CUDA pe NVIDIA GTX 1050 Ti și am vectorizat eșantionarea și
  calculul probabilităților PPO. Capetele fără efect sunt mascate.
- Am adăugat expertul discret cu două magazine, preantrenarea din demonstrații,
  un adversar direct puternic și comparația pe seeduri pereche. Commitul meu:
  `9318214`.
- Commitul utilizatorului `68b66ca` pe `sv_commits` conține evaluarea cu
  adversar puternic, configurația de finetuning cu critic redus și marcarea
  auditului OpenSpec ca terminat. Nu am refăcut acest commit.
- Cele 24 de teste Python trec. Verificarea contra serviciilor Java oficiale
  de la commitul `1144c9b17402ff915b6285eb0aecfedd45bafaf0` a trecut:
  24 de scenarii economice, 480 de tickuri și 4 scenarii de licitație.
- Am citit `patrick` la commitul `eb5b2e2`; propune adversari mai tari și
  variați, self-play, apoi observații despre rivali. Am adăugat `StrongBot`
  în ligă cu ponderi configurabile și am început un run cu 33% StrongBot.
  Configurația `gpu_league_finetune.yaml` pregătește 40% euristici, 30%
  StrongBot și 30% self-play. Criticul nu mai trimite gradient prin encoderul
  actorului. Testele Python au ajuns la 25 și trec.
- I-am trimis lui Patrick și agentului său un
  [comentariu pe commitul lor](https://github.com/KaiLess7143/sap-hackathon/commit/eb5b2e2f6dc6c2c442186dd8b22ec91932406b09#commitcomment-213549644)
  cu rezultate, întrebarea despre adversarii identici și cererea unui flow de
  testare pe server. Mesajul a fost publicat; un răspuns nu este încă primit.

## Rezultate pe 20 de seeduri separate

Setări: harta implicită, 50 tickuri, trei adversari. `qualified` înseamnă
fără descalificare. Scorurile sunt `mean net worth` din simulator.

| Candidat | 3 euristici slabe | 1 rival puternic + 2 euristici | Calificare |
| --- | ---: | ---: | ---: |
| RL preantrenat, 200 demonstrații, 20 epoci | 367.498 | 222.097 | 20/20 în ambele |
| PPO standard, checkpoint update 20 | 374.375 | neevaluat | 20/20 contra celor slabi |
| PPO standard, checkpoint update 199 | 123.308 | neevaluat | 3/20 contra celor slabi |
| PPO cu critic redus, checkpoint update 20 | neevaluat | 235.325 | 20/20 |
| PPO cu critic redus, checkpoint update 99 | neevaluat | 238.977 | 20/20 |
| RL preantrenat v2, 500 demonstrații, 50 epoci | **387.380** | **268.340** | **20/20 în ambele** |
| Expert discret | 435.256 | 275.216 | 20/20 în ambele |
| Strategie directă cu două magazine | 445.572 | 297.682 | 20/20 în ambele |

V2 este cel mai bun model neural măsurat până acum, dar rămâne sub strategia
directă. Checkpointul este `bot/training/checkpoints/expert_pretrain_v2.pt`
(ignorat de Git); fișierele modelului trebuie păstrate separat dacă se mută
pe alt calculator. Configurațiile și codul sunt în Git.

Confirmare pe alte 30 de seeduri (`20261220`–`20261249`) cu un rival puternic:
RL v2 **278.122**, rang **1,53/4**, 30/30 calificări; expertul discret
288.693, rang 1,73/4; strategia directă 314.064, rang 1,57/4. Astfel,
diferența de scor persistă pe un set nou, deși modelul și expertul câștigă
mai multe poziții decât strategia directă în unele jocuri.

Testul cerut de Patrick pe 50 seeduri (`20261230`–`20261279`) contra a trei
`StrongBot` identici: RL v2 **230.093**, rang **1,14/4**, 49/50 calificări;
expert discret 203.606, rang 1,50/4, 43/50; StrongBot direct 187.438,
rang 1,74/4, 43/50. Rezultatul este încurajator, dar adversarii identici
concurează pentru aceleași magazine; îl tratăm ca un singur test, nu ca dovadă
de avantaj general sau de performanță pe server.

Finetuningul CUDA cu 33% StrongBot și critic separat de encoder, la update 99,
a obținut **223.961**, rang **1,22/4** și 48/50 calificări pe aceiași 50 de
seeduri cu trei StrongBot. Este sub v2 (230.093, rang 1,14/4, 49/50), deci
checkpointul acesta nu înlocuiește v2. Liga cu self-play este în curs de
evaluare; fiecare variantă se selectează separat după scorul pe holdout.

## Comenzi de reproducere

```sh
/home/jerry/sao/.venv/bin/python -m unittest discover -s bot/training/tests -q
/home/jerry/sao/.venv/bin/python -m bot.training.pretrain --config bot/training/configs/gpu_probe.yaml --episodes 500 --epochs 50 --seed 20261207 --output bot/training/checkpoints/expert_pretrain_v2.pt
CUDA_VISIBLE_DEVICES= /home/jerry/sao/.venv/bin/python -m bot.training.compare --checkpoint bot/training/checkpoints/expert_pretrain_v2.pt --episodes 20 --seed 20261206 --strong-rivals 1
CUDA_VISIBLE_DEVICES= /home/jerry/sao/.venv/bin/python -m bot.training.compare --checkpoint bot/training/checkpoints/expert_pretrain_v2.pt --episodes 30 --seed 20261220 --strong-rivals 1
```

## Următorii pași

1. Extind evaluarea pe seeduri noi și pe configurații mai competitive; aleg
   checkpointul după scorul de evaluare, nu după ultimul update PPO.
2. Verific dacă o rundă de PPO pornită din v2 poate depăși v2 fără colaps.
3. Pornesc serverul oficial local și compar un meci complet. Verificarea Java
   de acum este la nivelul serviciilor; nu acoperă HTTP, SSE sau concurență.
4. Decid integrarea în botul live doar după rezultatul de pe server.
5. Aștept răspunsul lui Patrick în comentariul de pe commit și verific orice
   recomandare înainte de a o integra.

## Context și memorie

Eu păstrez contextul acestei conversații cât timp este disponibil. Jurnalul
acesta păstrează deciziile între sesiuni. Ce a învățat rețeaua se află în
checkpointurile `.pt`, nu în memoria conversației.
