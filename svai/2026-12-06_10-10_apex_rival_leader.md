# Rival Leader · Apex · 6 decembrie 2026, 10:10 EET

Modelul `rule:apex_closeout` pornește de la Apex al lui Patrick, versiunea din `38a25d1`. În meciul real de referință din `runs/live/20261206T070642Z-apex-Q_Jumper/summary.md`, Q Jumper a terminat pe locul 6 din 18 cu 2.049.675.

La decizia de la tickul 499, botul calculează încasările din ultima vânzare și valoarea mărfii care va rămâne pe raft. Pentru fiecare magazin compară păstrarea livrărilor cu anularea unui contract care expiră la tickul 500. Include rambursarea, capacitatea raftului și cererea pe fiecare zonă. Alege anularea numai dacă aduce mai multă avere. Dacă serverul refuză anularea, prețul ține cont de livrarea încă programată. Limita de o anulare pe magazin reduce numărul de cereri în ultimul tick. Licitația, prețurile și contractele până la penultimul tick sunt cele ale lui Patrick.

| Comparație în simulator | Perechi | Diferență medie de avere | Mai bine / egal / mai slab | Top 7, original → variantă |
|---|---:|---:|---:|---:|
| Închidere, selecție | 12 | +1.266 | 11 / 1 / 0 | 12 → 12 |
| Prețuri de profit din tickul 400, selecție | 12 | −4.169 | 3 / 0 / 9 | 12 → 12 |
| Închidere, seeduri noi | 20 | +1.149 | 19 / 1 / 0 | 19 → 19 |

Fiecare pereche folosește aceeași hartă, același loc în echipă, aceiași 19 adversari și același seed pentru ambele versiuni. Două hărți și două componențe de adversari alternează. O componență folosește profiluri extrase dintr-un meci real, iar cealaltă repetă jucători din primii opt ai acelui meci. Licitația folosește pași de 100 ms. Fiecare pereche a avut aceleași magazine și același cash după licitație. Toate variantele s-au calificat. Pe setul nou, media originalului a fost 2.167.134, iar media variantei 2.168.283. Avantajul este mic, aproximativ 0,053%. Simulatorul nu măsoară latența HTTP din ultimul tick.

Datele pe perechi sunt în [selecție](20261206_apex_paired/closeout.json), [alternativa de preț](20261206_apex_paired/harvest.json) și [verificarea pe seeduri noi](20261206_apex_paired/holdout.json). Testele strategiei și ale clientului au trecut. Un test separat compară decizia cu toate prețurile și ambele opțiuni pentru un contract, folosind motorul jocului.

Pe Durlea, contul **Rival Leader** a fost confirmat prin `/teams/me`. Un singur client a deschis conexiunea de lobby la 10:09:51 EET pentru următoarea rundă. Starea la publicarea acestei note era `LOBBY`, tick 0. Un clasament real pentru acest model va exista după meci.
