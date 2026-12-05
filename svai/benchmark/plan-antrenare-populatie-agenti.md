# Plan: antrenarea unei populații de agenți competitivi

**Stare: plan confirmat de utilizator; urmează implementarea și antrenarea.**

## Obiectiv

Construim mai multe strategii care pot câștiga într-un lobby de 20 de echipe. Nu optimizăm doar averea medie a unui singur PPO și nu declarăm succesul după victoria lui contra unor euristici slabe. Obiectivul principal este **maximizarea averii nete finale**. Botul trebuie să se califice cumpărând cel puțin un magazin; fără calificare, rezultatul nu contează ca reușită. Rangul este determinat de net worth între echipele calificate. Costurile și veniturile explică felul în care se obține scorul, nu înlocuiesc obiectivul de avere.

## Fapte verificate despre informația dinaintea licitației

Observația curentă transmite public către agent, înaintea licitației:

- capacitatea raftului fiecărui magazin;
- zonele deservite de fiecare magazin;
- populația fiecărei zone;
- magazinele încă deschise, oferta maximă curentă și timpul rămas;
- soldul propriu, magazinele deja deținute și informații publice despre adversari.

Prin urmare, agentul poate compara un magazin cu o zonă mare cu unul care deservește mai multe zone, estima cererea acoperită și ține cont de banii rămași pentru contracte. Datele hărții nu trebuie ghicite din rezultatele licitației. Informația privată a rivalilor, precum stocul și contractele lor, rămâne ascunsă unde regulile serverului o ascund.

API-ul serverului documentează `GET /game/state`, `GET /game/map`, `GET /stores/{id}` și `GET /suppliers`; harta curentă și informația publică se descoperă în runtime, fiindcă organizatorii pot încărca altă hartă. Nu hardcodăm `default` ca singura opțiune. Serverul local citit pentru această analiză este checkoutul `/tmp/spicerush-official-20261205` la commitul `1144c9b`. API-ul HTTP din sandbox nu expune acum `/game/state` (portul 8080 răspunde `Not Found`, iar serviciile 8081/8082 nu ascultă), deci analiza serverului live este bazată pe sursa și manualul checkoutului, nu pe o rundă activă.

Manualul serverului definește scorul final ca sold + inventar evaluat la cel mai ieftin preț de furnizor + valoarea curentă rambursabilă a contractelor QUEUED/ACTIVE. Magazinele cumpărate nu au valoare de revânzare. Defaultul local descris este sold inițial 100.000, 50 tickuri de joc la 2 secunde, licitații de 10 secunde; serverul permite contraoferte după cooldown, iar ordinea și configurația licitației pot varia. Antrenarea trebuie să folosească durata de 10 secunde și scoringul exact, nu setarea istorică de 1 secundă.

Pe harta default sunt 8 zone, 24 magazine și 7 furnizori; 5 magazine deservesc câte două zone. Cu 20 de echipe și cel mult două magazine per echipă, există suficientă ofertă totală pentru prima calificare, însă licitațiile pentru magazine secundare pot lăsa participanți fără oportunitate dacă strategia nu ține cont de magazinele rămase.

## Cerință nouă: cunoaștere și memorie pentru fiecare bot

Fiecare candidat, indiferent dacă este PPO sau strategie cu reguli, trebuie să ia decizia din același set de informații legale și disponibile. Înainte de licitații primește harta completă: legătura magazin–zone, populația fiecărei zone, capacitatea fiecărui raft, furnizorii și prețurile/capacitățile lor, plus regulile și soldul inițial. Datele statice se încarcă și se păstrează pentru tot meciul; botul nu trebuie să redescopere structura hărții din licitații.

Pe măsură ce jocul avansează, fiecare bot își actualizează memoria cu starea publică observabilă: cine a câștigat fiecare magazin, valoarea ofertelor vizibile, cine are magazine, disponibilitatea rundelor și schimbările publice din piață. Separat păstrează starea proprie: sold, costuri/contracte proprii, stoc/preț propriu și acțiunile trimise. În deciziile viitoare poate folosi un rezumat al comportamentului observat al rivalilor (de exemplu, cât de sus licitează și ce magazine preferă), cu timestamp/rundă ca să nu trateze informația veche ca stare actuală.

Nu presupunem acces la date pe care jocul le ascunde, cum ar fi stocul privat ori contractele private ale rivalilor. Memorie persistentă între meciuri poate păstra numai reguli învățate și statistici anonimizate/permise; nu trebuie să transforme informația privată dintr-un meci într-un avantaj în următorul. Înainte de antrenare verificăm prin teste că PPO și toți botii regulați primesc aceleași fapte publice, iar rivalul nu poate citi accidental starea internă privată a altuia.

## De ce benchmarkul curent nu e suficient

Raportul existent a pus cei 19 candidați împreună în 50 de jocuri. PPO40 a avut net worth mediu 130.792 și rang 1,78; PPO_storefirst100 123.659 și rang 2,02. Majoritatea stilurilor fixe au fost mult în urma lor. Asta măsoară performanța în acel roster dezechilibrat. Nu demonstrează că PPO poate câștiga contra unor adversari antrenați la același nivel și nici că celelalte stiluri au fost optimizate.

## Plan de lucru propus

### 1. Instrumentăm contabilitatea și stabilim linia de bază

Extindem exportul fiecărui meci astfel încât pentru fiecare bot să avem: sold la start/final, cheltuieli și preț câștigător la licitație, magazine deținute, costuri de aprovizionare, venituri din vânzări, profit, calificare, rang și victorii. Salvăm seedul, locul, rosterul, configurația jocului și fingerprintul hărții. Verificăm reconcilierea banilor cu regulile motorului înainte să interpretăm scorurile.

În aceeași etapă, adăugăm un adaptor comun de observație pentru toate strategiile. Adaptorul oferă faptele statice ale hărții și memoria dinamică publică/proprie într-un format comun; strategiile fixe pot avea alte reguli de decizie, dar nu pot primi mai puține date decât PPO sau să citească secretele rivals.

### 2. Construim un evaluator echilibrat

- Fiecare candidat joacă pe aceleași seeduri și pe locuri rotite.
- Fiecare meci are 20 echipe; adversarii includ celelalte politici candidate, snapshoturi din generații anterioare și controale tari, nu umplere predominantă cu boturi slabe.
- Evaluăm fiecare candidat atât într-un amestec de ligă, cât și într-un lobby cu copii ale celor mai bune politici, ca să vedem dacă poate exploata un singur rival sau rămâne competitiv contra unor comportamente similare.
- Raportăm rata de victorii, rata de calificare, rangul, averea, profitul, costul magazinului, rata de utilizare a magazinului, rezultatele pe loc/seed și intervale de încredere pereche. Păstrăm un set de seeduri pentru selecție și alt set neatins pentru confirmarea finală.

### 3. Învățăm strategii variate care își pot schimba decizia

Pornim o populație de politici, nu un singur agent. Toți învață să optimizeze victoria, dar fiecare membru primește adversari și situații diferite: economisirea capitalului, licitarea pe magazine cu acoperire multi-zonă, cumpărarea eficientă a unui magazin cu o zonă, investiție într-un al doilea magazin doar când există bani și oportunitate, prețuri agresive, marjă mai mare și aprovizionare de la unul sau mai mulți furnizori.

Acestea sunt stiluri inițiale de explorare, nu roluri rigide. Politica vede starea licitației și poate schimba comportamentul în funcție de sold, magazine rămase, ofertă curentă, concurenți și oportunități de vânzare. Recompensa principală încurajează câștigarea jocului; calificarea fără magazin primește penalizare puternică; averea/profitul și eficiența capitalului rămân semnale secundare, ca să nu învețe să păstreze bani cu prețul pierderii meciului.

Păstrăm generațiile care obțin rezultate bune contra generațiilor precedente și contra altor membri ai populației. Populația și arhiva de strategii nu au o limită fixă de candidați: din rezultate pot apărea ramuri și variante noi, iar fiecare păstrează o identitate/linie de origine pentru benchmark. Creăm atât variante rapide, cu explorare și actualizare mai puternică atunci când adversarii schimbă stilul, cât și variante conservatoare care protejează bugetul și schimbă planul numai când valoarea estimată justifică riscul. Politicile văd starea publică la fiecare pas și pot totuși să-și schimbe acțiunea dinamic; aceste profile definesc presiunea de explorare, nu o regulă rigidă în joc. Nu declarăm câștigător niciun descendent fără comparație pe seeduri și locuri identice contra modelelor tari.

### 4. Tuning economic al licitației

Pentru fiecare magazin estimăm valoarea incrementală: populație acoperită și suprapunere cu magazinele proprii/adverse, capacitate de raft, rating/cerere estimată, costul furnizorilor, bani rezervați pentru contracte și probabilitatea de a câștiga licitația. Oferta maximă va depinde de valoarea estimată și de costul de oportunitate al banilor. Un magazin multi-zonă poate merita mai mult dacă vinde efectiv în ambele zone; nu îi atribuim automat un bonus necondiționat. Un magazin cu o zonă poate fi alegerea câștigătoare dacă prețul, capacitatea sau concurența fac investiția totală mai profitabilă.

Testăm separat strategii de primul magazin și de magazin secundar. Niciun agent nu licitează pentru al doilea magazin doar fiindcă are bani: compară beneficiul marginal cu riscul să rămână alte echipe necalificate și cu rezerva necesară pentru operare.

### 4a. Personalități complexe, cu decizii condiționate de piață

Toate personalitățile folosesc aceleași observații/memorie publică, dar pot învăța valori și preferințe diferite. Exemple de candidați dinamici pentru ligă:

- **Value/ROI:** calculează cererea aproximativă pe zonă din populație, rating, magazinele concurente și capacitatea de raft; plafonează oferta ca proporție din profitul așteptat după furnizare.
- **Portfolio/coverage:** preferă acoperire nouă în zone unde agentul nu are magazin și evită să plătească de două ori pentru aceeași populație; trece la magazin cu o zonă dacă acela oferă profit incremental mai bun.
- **Auction opportunist:** observă ofertele și istoricul public de bidding, evită licitațiile unde prețul depășește valoarea estimată și mută bugetul la următoarea oportunitate; în ultimele runde crește oferta numai dacă e necesar pentru calificare.
- **Demand/price optimizer:** estimează prețul care maximizează vânzările profitabile sub elasticitatea cererii, rating, stoc și concurența pe fiecare zonă; schimbă prețul dacă vânzările/ratingul public indică suprapreț ori stockout.
- **Supply allocator:** alege unul sau mai mulți furnizori în funcție de preț, capacitate și încărcarea observată; dimensionează contractul la cererea estimată și soldul rămas.
- **Adaptive blend:** selectează dinamic între aceste planuri în funcție de starea meciului, sold, tick rămas și adversarii observați. Niciuna nu este obligată să rămână într-un singur rol.

Acestea sunt profile candidate pentru explorare, nu reguli care garantează câștig. Fiecare variantă trebuie să concureze și să fie ajustată în self-play; păstrăm numai cele care cresc net worth final contra adversarilor tari.

### 5. Selecția finaliștilor și condiția de oprire

Un candidat ajunge finalist doar dacă se califică în toate jocurile de confirmare și are rezultate competitive contra populației tari pe seeduri nefolosite. Publicăm distribuția completă, nu doar media. Alegem mai mulți finaliști cu stiluri distincte dacă au rate de victorie apropiate; altfel păstrăm numai candidații care demonstrează avantaj măsurabil.

## Etape și livrabile

1. **Evaluare/reconciliere contabilă**: CSV per echipă/per joc și baseline cu seat rotation.
2. **Benchmark corectat**: dueluri pereche și lobby-uri egale între cei mai buni candidați existenți.
3. **Populație RL**: politici cu inițializări și presiuni de explorare diferite, adversari snapshot, arhivă fără plafon fix și selecție pe net worth contra modele puternice.
4. **Personalități complexe**: implementează profile dinamice ROI, portfolio, opportunist, pricing și supplier, toate cu memorie și observație publică comună.
5. **Tuning de magazine/licitare**: evaluare pe hartă cu ablații pentru valoare multi-zonă, buget de operare și al doilea magazin.
6. **Confirmare**: seeduri held-out și meciuri oficiale de 20 de echipe; grafice și jurnal datat în `svai`.

După fiecare etapă publicăm commit și update cu configurația, seedurile, câți jucători au fost în fiecare meci, rezultate și următorul pas. Antrenarea CUDA începe numai după aprobarea acestui plan.

Decizii primite de la utilizator: maximizăm net worth final; minimum de calificare este un magazin; fiecare agent folosește toate datele publice obținute pentru a-și forma și schimba strategia. Datele private neexpuse de API nu sunt accesibile botului.

