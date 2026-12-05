# Planul experimentului: mai mulți agenți SpiceRush

Actualizat: 2026-12-05, ora Europe/Bucharest. Responsabil pentru antrenare,
simulare și raportare: agentul Codex de pe serverul cu GTX 1050 Ti.

## Ținta curentă după 15:44

Utilizatorul a ridicat ținta de la 10 la **20 de jucători**. Toate turneele
strategice noi au candidatul și 19 adversari. Observația V5 reprezintă
19 rivali; checkpointurile vechi V4 sunt migrate explicit, nu încărcate
direct. În primele 100 de seeduri noi de 20 de jucători, RL PPO update 40
a avut 178.340 mean net worth și 100/100 calificări; update 20 a avut
177.448 și 100/100. Un singur meci local pe serverul oficial a confirmat
calificarea RL, dar scorul lui a fost 92.862, sub AdaptiveBot 106.910.
Detaliile și limitele sunt în `svai/2026-12-05_16-02_update.md`.

Fără magazin, agentul este DNQ/DNS și nu poate vinde. Pentru 20 de jucători
pe harta cu 24 de magazine, calificarea este prima condiție de selecție;
scorul și rangul sunt comparate numai cu numărul de calificări alături.
Secțiunile mai jos descriu și etapele istorice cu 10 și 4 jucători.

## Obiectivul final

La sfârșitul sesiunii vrem **mai mulți candidați cu stiluri de joc diferite**,
fiecare cu cod/configurație/checkpoint identificabil, și un turneu corect
între ei. Alegem strategia pentru botul de concurs pe baza net worth,
clasamentului și calificării, apoi o verificăm pe serverul oficial. Un model
RL care a făcut multe updateuri nu este automat un candidat bun: trebuie să
bată alternativele măsurate.

**Regulă nouă de la utilizator:** de acum toate meciurile de evaluare și
antrenare strategică au minimum **10 jucători** (candidatul + cel puțin nouă
adversari). Testele unitare mici pentru reguli rămân scenarii tehnice, nu
rezultate de performanță. Rezultatele vechi cu patru jucători rămân în jurnal
ca istoric și nu sunt comparate direct cu rezultatele noi.

**Calificarea este obligatorie:** fără cel puțin un magazin câștigat la
licitație, agentul nu poate vinde în runda de joc. Măsurăm separat numărul de
calificări și punem orice echipă calificată înaintea uneia fără magazin în
clasamentul experimentelor. Antrenarea penalizează imediat tranziția din
licitație fără magazin. Un finalist trebuie să se califice în toate meciurile
de validare; o medie mare a banilor păstrați fără magazin nu îl salvează.

„Personalitate” în acest plan înseamnă o politică de decizie diferită:
licitație agresivă sau conservatoare, preț mic pentru rating, aprovizionare
cu premium ca să câștige capacitatea, ori echilibru între profit și risc.
Pentru modelele RL, personalitatea vine din datele de demonstrație, adversarii
din ligă și recompensă; pentru boții de reguli vine din parametri expliciți.

## Starea exactă acum

1. Simulatorul include regulile din commitul oficial `1144c9b` și a trecut
   verificarea față de serviciile Java: 24 de scenarii economice, 480 de
   tickuri, 4 scenarii de licitație. Aceasta nu este încă validare HTTP/SSE.
2. CUDA funcționează pe GTX 1050 Ti. Am reparat capetele PPO irelevante și
   am vectorizat partea de probabilități. Din 500 demonstrații și 50 epoci
   de imitare am obținut `expert_pretrain_v2.pt`.
3. Patrick a descoperit un avantaj artificial în comparația inițială:
   learnerul semna mereu primul contractele și câștiga egalitățile la
   furnizor. Am randomizat ordinea la fiecare tick și am schimbat rangul la
   egalitate în sens conservator. Rezultatul v2 contra a trei `StrongBot`, pe
   50 seeduri, a scăzut de la 230.093 la **159.618 net worth**, rang
   **1,74/4**, 49/50 calificări. `StrongBot` are 111.349, rang 2,54/4,
   43/50 în același test. Acest test folosește adversari identici, deci nu
   stabilește performanța generală.
4. Finetuningul cu 33% StrongBot și liga cu 30% self-play au produs
   checkpointuri separate. Pe evaluarea corectată cu 50 seeduri și trei
   StrongBot, self-play update 99 a obținut 155.912, sub v2 (159.618).
5. Am implementat memorie din date publice: oferte văzute la poll, sold și
   venit pe leaderboard, schimbarea soldului și media capacității folosite
   la furnizori pe ultimele cinci tickuri. Versiunea observației urcă la 3;
   checkpointurile vechi se evaluează separat și nu se reiau direct în v3.
   Prima imitare v3 a obținut 112.813 pe același holdout, sub v2; memoria
   încă nu a demonstrat un avantaj.
6. I-am trimis lui Patrick rezultatele și cererea să preia adaptorul HTTP/SSE
   pentru un meci local pe serverul oficial. Răspunsul lui a identificat
   problema de prioritate la contracte; am confirmat-o experimental.

## Candidații pe care îi păstrăm

| Candidat | Stil | Cum este creat | Stare |
| --- | --- | --- | --- |
| Expert direct (`StrongBot`) | două magazine, ofertă mică, preț 45, aprovizionare mare | reguli explicite | baseline, nemodificat |
| AdaptiveBot | fallback la un magazin cu o zonă, preț 44, 100 unități/tick | sweep cu 48 combinații | 214.061, 50/50 în lobby de 10 |
| Expert discret | aceleași idei, limitat la acțiunile modelului | reguli `expert.py` | baseline pentru limita spațiului de acțiuni |
| RL v2 | imită expertul, fără memorie de rivali | 500 demonstrații, 50 epoci | checkpoint păstrat |
| RL cu ligă StrongBot | învață și contra unui adversar mai tare | PPO din v2, 33% StrongBot | checkpointuri de evaluat |
| RL cu self-play | întâlnește politici mai vechi ale sale | PPO din v2, ligă 40/30/30 | checkpointuri de evaluat |
| RL v3 cu memorie | vede tipare publice ale rivalilor | 500 demonstrații, 50 epoci în lobby de 4 | sub v2 pe holdoutul vechi; checkpoint păstrat |
| RL v5 cu 10 jucători | imită expertul discret nou într-un lobby aglomerat | 700 demonstrații, 60 epoci | 168.951, 50/50 pe holdout de 10 jucători |
| MultiSupplier | cumpără 1–2 magazine, împarte aprovizionarea pe trei furnizori | reguli separate | 212.056, 20/20 în testul preliminar cu 10 jucători |
| Boți de stres | licitație all-in, preț mic, hoarding, sloppy | reguli separate | construiți; nu îi selectăm fără calificare constantă |

Nu voi antrena exclusiv contra tuturor boților de stres: o parte rămân
*holdout*, adică adversari pe care modelul nu i-a văzut, pentru a testa
generalizarea. Patrick a recomandat explicit supplier hoarder, high bidder,
price cutter și botul de referință oficial ca adversari de holdout.

## Cum folosim 1–2 ore de antrenare

1. **Corectitudine înainte de viteză:** rulez cele 27 de teste Python și
   comparația corectată; verific checkpointurile v2, StrongBot fine-tune și
   liga self-play pe aceleași 50 seeduri. Salvez tabelul în jurnal.
2. **Date și model cu memorie:** generează demonstrații în simulatorul cu
   observație v3; antrenez imitarea pe GPU și păstrez cel puțin un checkpoint
   intermediar și unul final. Verific că scorul pe seeduri nefolosite crește,
   nu doar că lossul scade.
3. **Finetuning cu ligă variată:** rulez PPO pornind din modelul v3, cu
   adversari euristici, StrongBot și self-play. Salvez periodic checkpointuri
   (de exemplu la fiecare 20 updateuri). Dacă scorul holdout scade repetat,
   opresc acea variantă și revin la cel mai bun checkpoint.
4. **Stiluri diferite:** rulez o a doua variantă cu alt amestec de adversari
   și/sau altă agresivitate în acțiuni; construiesc separat boții de stres.
   Fiecare variantă primește un nume, config și rezultate separate.
5. **Turneu:** finaliștii joacă pe minimum 50 seeduri noi cu cel puțin zece
   jucători, cu rotația locului
   în meci și ordinea acțiunilor amestecată. Rulez adversari puternici și un
   grup eterogen, de fiecare dată cu minimum nouă rivali. Raportez mean
   net worth, rangul mediu, numărul de calificări și variația scorului.
6. **Server real:** Patrick pregătește adaptorul HTTP/SSE; eu îl rulez cu
   aceeași configurație pentru model și StrongBot. Dacă modelul nu are un
   avantaj clar, păstrăm regulile StrongBot pentru botul de concurs.

Durata este un buget de experiment, nu o obligație de a rula GPU fără
evaluare. Simulatorul este în principal CPU; GPU accelerează optimizarea
rețelei. Timpul este folosit unde scorul pe holdout indică progres.

## Criteriul de alegere

Un model neural devine candidat pentru portare numai dacă depășește
`StrongBot` la mean net worth pe cel puțin 50 de seeduri fixe contra a nouă
rivali, rămâne competitiv contra unui pool eterogen, se califică în
toate jocurile de validare și apoi demonstrează avantaj într-un meci pe serverul
oficial. În caz contrar, strategia directă rămâne candidat pentru botul live.
Niciun rezultat doar din simulator nu justifică portarea automată.

## Comunicare și evidență

La fiecare 2–5 minute de lucru sau la un rezultat important, actualizez
`svai/rl-progress.md` cu ora, comanda, seedurile, checkpointul și concluzia.
Verific periodic ramura și comentariile lui Patrick; notez separat mesajul
trimis, răspunsul primit și schimbarea efectiv implementată. Fac commit/push
aproximativ la fiecare 10 minute. Checkpointurile `.pt` sunt ignorate de Git,
deci păstrez calea și metadatele lor în jurnal; pentru transfer trebuie
copiate ca artefacte binare.
