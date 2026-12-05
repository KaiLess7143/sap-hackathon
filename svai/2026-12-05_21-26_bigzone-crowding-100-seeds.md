# Extins testul de aglomerare BigZoneFighter la 100 de seed-uri

**Data și ora:** 2026-12-05 21:26 (Europe/Bucharest)  
**Branch:** `codex/bigzone-crowding-study`  
**Raport și grafice:** [rezultatele complete](benchmark/bigzone-crowding-100-seed-2026-12-05/report.md)

## Rulare

Am rulat **400 de jocuri**: câte 100 pentru lobby-urile cu 1, 5, 10 și 15 copii BigZoneFighter. Fiecare joc a avut 20 de echipe, 200 de tickuri și aceiași seed-uri `20261400`–`20261499` în toate cele patru scenarii. Locurile și ordinea deciziilor au fost randomizate per seed. Adversarii au fost `rival_reader`, `bargain_hunter`, `queue_jumper`, `sniper` și `monopoly_hunter`, distribuiți echilibrat între locurile rămase.

Am păstrat simulatorul și strategiile neschimbate. Jocurile au folosit patru procese CPU și au durat 73,2 secunde. Am folosit CUDA pe GTX 1050 Ti pentru agregarea mediei, medianei și deviației standard; bucla jocului rule-based nu folosește GPU. Locurile au fost amestecate per seed, iar simulatorul a amestecat ordinea ofertelor de licitație.

## BigZoneFighter în lobby-uri aglomerate

| Copii BigZone / lobby | Avere netă medie / copie | Cash mediu / copie | Rang mediu | Jocuri cu un BigZone pe locul 1 | Calificări |
|---:|---:|---:|---:|---:|---:|
| 1 | 419.916 | 413.778 | 9,10 | 4/100 | 100/100 |
| 5 | 369.161 | 363.962 | 10,17 | 23/100 | 500/500 |
| 10 | 321.694 | 317.356 | 11,49 | 25/100 | 978/1.000 (97,8%) |
| 15 | 283.015 | 279.588 | 12,68 | 31/100 | 1.180/1.500 (78,7%) |

Diferența pereche față de un singur BigZone a fost −50.755 la 5 copii, −98.222 la 10 și −136.901 la 15. Toate intervalele aproximative de 95% exclud zero. Rangul mediu s-a înrăutățit cu 1,07, 2,39, respectiv 3,58 locuri. Scăderea de la 5 copii era neconcludentă în primul eșantion de numai 20 de seed-uri; cele 100 de seed-uri comune indică acum o scădere mai stabilă.

La 15 copii, aproape 21% dintre participările BigZone nu se califică. Deși grupul BigZone a avut cel puțin un loc 1 în 31 din 100 de jocuri, fiecare copie individuală câștigă rar: sunt 31 de locuri 1 din 1.500 de participări. Asta separă șansa grupului de a câștiga un joc de randamentul fiecărui agent.

## Adversarii care au rezistat

`queue_jumper` a avut cea mai mare avere medie în scenariile cu 1–10 copii BigZone (450.311, 425.840 și 415.313). Cu 15 copii BigZone, `rival_reader` a condus adversarii rămași cu 518.942 avere medie și rang mediu 3,22. Fiecare adversar are mai puține locuri și observații în lobby-urile cu mai multe copii BigZone; raportul arată efectivele exacte.

## Concluzie

Concentrarea pe aceleași zone mari devine tot mai costisitoare pe măsură ce clonele BigZone se înmulțesc. Cu 5 copii încă se califică toate, dar randamentul mediu scade; la 10–15, scad și averea, rangul și rata de calificare. `queue_jumper` și `rival_reader` au fost mai robuste în lobby-urile aglomerate.

## Fișiere

- Raport, intervale și grafic: `svai/benchmark/bigzone-crowding-100-seed-2026-12-05/report.md`
- Jocuri pe seat: `games.csv`; agregate: `bigzone_by_crowding.csv`, `opponents_by_crowding.csv`, `paired_deltas.csv`
- Înregistrări complete pe seed: `records/`
