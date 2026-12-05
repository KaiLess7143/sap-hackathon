# Test de aglomerare — BigZoneFighter

**Data și ora:** 2026-12-05 21:17 (Europe/Bucharest)  
**Branch:** `codex/bigzone-crowding-study`  
**Raport complet:** [crowding study](benchmark/bigzone-crowding-paired-2026-12-05/report.md)

## Configurație

Am rulat 80 de jocuri: câte 20 în lobby-uri de 20 de echipe cu 1, 5, 10 sau 15 copii BigZoneFighter. Locurile rămase au fost ocupate echilibrat de cei cinci boți care au avut rezultate bune în evaluarea anterioară: `rival_reader`, `bargain_hunter`, `queue_jumper`, `sniper` și `monopoly_hunter`. Toate scenariile au folosit aceleași 20 de seed-uri și aceeași hartă/reguli. Fiecare joc a avut 200 de tickuri.

Nu am modificat implementarea sau parametrii niciunui bot. Sunt instanțe separate ale strategiilor existente. Simularea s-a executat local cu patru workers în 14,7 secunde; politica rule-based nu folosește CUDA.

## Rezultat BigZoneFighter

| Copii BigZone în lobby | Avere netă medie / copie | Cash mediu / copie | Rang mediu | Jocuri cu un BigZone pe locul 1 | Calificări |
|---:|---:|---:|---:|---:|---:|
| 1 | 404.075 | 398.284 | 9,70 | 0/20 | 20/20 |
| 5 | 364.713 | 359.779 | 10,46 | 4/20 | 100/100 |
| 10 | 318.591 | 314.340 | 11,59 | 4/20 | 193/200 (96,5%) |
| 15 | 284.899 | 281.447 | 12,64 | 5/20 | 235/300 (78,3%) |

Comparația pereche cu lobby-ul de o singură copie arată o scădere medie de 39.361 la 5 copii, dar intervalul aproximativ de 95% include zero. La 10 copii scăderea este 85.484, cu intervalul `[-137.637, -33.330]`; la 15 copii este 119.175, cu intervalul `[-170.387, -67.963]`. Rangul mediu se înrăutățește cu 1,89 locuri la 10 copii și cu 2,94 locuri la 15.

**Interpretare:** strategia nu cedează clar la 5 copii în acest eșantion, dar pierde din avere și rang când 10–15 agenți licitează pe aceleași magazine mari. La 15 copii, aproape 22% dintre participările BigZone nu se califică, în principal fiindcă nu obțin magazin. Asta susține riscul pe care l-ai anticipat: țintirea acelorași zone mari face ca unii agenți să rămână fără magazin sau să plătească prea mult.

## Cum au mers ceilalți

`queue_jumper` a rămas puternic pe măsură ce creștea numărul de BigZone: avere medie 418.509 la 5 copii, 440.325 la 10 și 476.678 la 15. În lobby-ul cu 15 copii BigZone, `rival_reader` a avut cea mai mare avere medie dintre adversarii rămași (540.891, rang mediu 2,40). Aceste grupuri au mai puține locuri pe măsură ce crește numărul de copii BigZone, deci numărul de observații diferă.

Rezultatul anterior de 638.253 avere medie pentru BigZone provenea dintr-un roster larg de 29 strategii diferite. Aici adversarii sunt intenționat mult mai puternici și se repetă; de aceea nivelul absolut nu trebuie comparat direct, ci efectul schimbării numărului de copii în cadrul acestui test pereche.

## Fișiere

- Raport, tabel și grafic: `svai/benchmark/bigzone-crowding-paired-2026-12-05/report.md`
- Date pe scenarii: `bigzone_by_crowding.csv`, `opponents_by_crowding.csv`, `paired_deltas.csv`
- Date pe fiecare loc/joc: `games.csv`
- Înregistrări complete: `records/`
- Runner reproductibil: `svai/benchmark/bigzone_crowding_study.py`
