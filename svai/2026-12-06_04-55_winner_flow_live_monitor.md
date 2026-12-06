# Winner: flow tournament și monitorizarea live — 2026-12-06 04:55 EET

## Obiectiv

Winner este botul de referință pentru următoarea rundă de lucru. Am verificat fluxul lui de licitație pe
`main`, l-am pus într-un câmp fără clone identice și am pornit separat un joc vizibil pe serverul Java local.

## Turneu offline: 20 de jocuri × 500 tick-uri

Rulare: `runs/results/20261206-0436-jerry-winner-monitor/flow_tournament.json`.

- 20 de echipe, fiecare joc cu 20 de strategii/configurații unice; numele fiecărui bot apare în raport.
- Cinci variante Winner cu ferestre și pași diferiți au jucat împotriva a 15 strategii distincte.
- Au fost incluși Diana, Sniper, Sniper T500, Adaptive Snipe, Adaptive Snipe T500 și Playbot Smart pentru
  competiție de licitație târzie.
- Ceasul de licitație simulat a avansat la 50 ms; licitațiile serverului se închid tot la intervalul de poll
  de 250 ms. Asta compară politica și ordinea ofertelor, nu latența HTTP reală.

| Bot | Net worth mediu | Mediană | Rang mediu | Victorii / 20 | Top 3 |
|---|---:|---:|---:|---:|---:|
| Winner current | 2,333,108 | 2,355,049 | 3.75 | 4 | 50% |
| Winner tight window | 2,385,151 | 2,314,748 | 3.95 | 6 | 50% |
| Winner large step | 2,309,338 | 2,317,034 | 4.40 | 1 | 45% |
| Winner small step | 2,267,055 | 2,221,166 | 5.00 | 1 | 30% |
| Winner early window | 2,213,230 | 2,352,002 | 5.00 | 2 | 35% |

Winner current a terminat în top 3 în jumătate din jocuri și a câștigat 4/20. Varianta tight a avut net worth
mediu mai mare cu aproximativ 52k, dar rang mediu cu 0.20 mai slab. La numai 20 de seed-uri, nu aleg încă o
variantă câștigătoare; următorul test trebuie să mărească numărul de seed-uri și să păstreze lineup-ul divers.

## Snipe și competiție

În turneul offline, Winner current a avut mediană de 650 ms pentru oferta câștigătoare și 2.2 oferte acceptate
în ultimele 700 ms pe joc. Rezultatele complete pe toate cele 20 de strategii și seed-urile sunt în JSON-ul de
mai sus.

## Joc Java vizibil, game ID 3

- Server local: `http://localhost:8081`; consola player: `/player/index.html`.
- 20 de boturi cu nume distincte, fiecare conectat cu cheia sa temporară ținută doar în proces; 500 tick-uri,
  tick de 500 ms, licitații de 10 secunde.
- La 04:55 EET jocul trecuse de licitații și Winner raporta tick-ul 45. Logurile temporare sunt în
  `/tmp/winner-local-live/`.
- În runda 52, Winner a trimis 89,000 pentru Aloe Water Market; oferta a fost acceptată HTTP 200. Avea
  16,491 ca ofertă curentă și botul a rămas cu 11,000. Aceasta a fost achiziția unui magazin bun, dar plata
  a consumat aproape tot bugetul de pornire.
- Snapshot-ul HTTP al fazei de licitație a arătat încercări efective de la mai mulți snipe-ri. Până la
  aproximativ runda 69, logurile aveau: Winner 2 oferte acceptate, Diana 3, Sniper 2, Sniper T500 5,
  Adaptive Snipe 0, Adaptive Snipe T500 3 și Playbot Smart 1. Numărătorile sunt parțiale; jocul continua.

### Defect de pornire găsit

Acest joc live nu a activat noul flux în pași mici al lui Winner. `play_live.py` apela
`configure_open_bidding()` numai dacă primea `--no-snipe` sau `--avoid-teams`; pornirea fără aceste opțiuni
a lăsat `Winner.live_auction=False`. De aceea oferta de 89,000 a folosit logica veche cu ofertă unică, chiar
dacă sursa curentă de pe `main` conține pașii live.

Am schimbat `bot/training/play_live.py` să configureze botul și când nu sunt date opțiuni suplimentare. Acest
patch afectează doar pornirile viitoare; procesul deja pornit nu se reîncarcă din fișier și jocul ID 3 rămâne
cu fluxul vechi. Următorul joc trebuie să confirme în log că Winner trimite ofertele incrementale la
fereastra de 1.5 s și răspunsul final la 350 ms.

## Rezultatul final al jocului Java, game ID 3 — 04:59 EET

| Loc | Bot | Net worth | Venit | Magazine |
|---:|---|---:|---:|---:|
| 1 | Apex | 1,370,343 | 2,773,912 | 2 |
| 2 | Rival Reader | 1,292,202 | 2,801,706 | 2 |
| 3 | Adaptive Snipe T500 | 1,111,924 | 2,830,509 | 2 |
| 4 | Winner Current | 1,022,210 | 2,091,744 | 1 |
| 5 | Sniper | 1,018,830 | 2,038,856 | 1 |
| 6 | Bargain Hunter T500 | 997,557 | 2,193,385 | 2 |

Winner a închis pe locul 4, la 348k sub Apex și cu un singur magazin. În runda 56 pentru al doilea
magazin, Winner a ofertat 1,140 cu circa 1.08 s rămase; Value Aggressive a ridicat la 11,969 și a câștigat.
Winner nu a mai răspuns. Asta e exact situația pentru care fluxul live în pași mici trebuie să fie activ.

Runda 52 arată același timing: Winner a ofertat 89k cu aproximativ 1.09 s înainte de închidere și a câștigat
Aloe Water Market. Cu 11k rămași, a pierdut licitația pentru al doilea magazin. Prin urmare jocul verifică
concurența live și snipe-rii, dar **nu** verifică noul Winner în pași, fiindcă procesul a pornit înainte de patch-ul
`play_live.py`.

Rezultatul complet e păstrat în `runs/results/20261206-0436-jerry-winner-monitor/local_java_game3.json`.

## Următorii pași

1. Las game ID 3 să se încheie; nu îl întrerup.
2. Am comparat rezultatul Winner cu ceilalți 19; HTTP/auction timings rămân în logurile temporare locale,
   iar clasamentul final e în JSON-ul din `runs/results/`.
3. La următoarea pornire folosesc codul corectat și verific separat dacă snipe-rii se contralicitează în
   fereastra finală; nu deduc latența din simulatorul Python.

## Fișiere și stare

- Cod turneu: `openspec/changes/catalog-strategies/real-field/winner_flow_tournament.py`
- Lansator Java: `openspec/changes/catalog-strategies/real-field/winner_local_live.py`
- Modificare pentru lansările viitoare: `bot/training/play_live.py`
- Game ID 3: în desfășurare la momentul acestei note.
