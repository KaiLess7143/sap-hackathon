# Apex actualizat și pregătirea finalei · 6 decembrie 2026, 10:21 EET

Am integrat ultimul cod al lui Patrick `222d43e`, publicat prin `3d27b23`. Include oferta de urgență când botul riscă să termine licitația fără magazin. Rival Leader așteaptă pe practice cu `apex_closeout`, care moștenește acest cod și adaugă alegerea economică pentru ultima vânzare.

| Variantă pe Apex actualizat | Perechi | Câștig mediu | Rezultate mai bune / egale / slabe | Top 7 original → variantă |
|---|---:|---:|---:|---:|
| Închidere, seeduri 814000–814019 | 20 | +1.149 | 19 / 1 / 0 | 19 → 19 |
| Închidere, seeduri 845600–845619 | 20 | +1.093 | 18 / 2 / 0 | 20 → 20 |
| Rezervă stoc 100%, selecție | 20 | +21.153 | 12 / 0 / 8 | 20 → 19 |
| Rezervă stoc 100%, seeduri noi | 40 | +19.797 | 21 / 0 / 19 | 38 → 37 |

Varianta de stoc are câștig mediu, dar dispersia rămâne mare. Pe setul nou a pierdut până la 143.536 față de reper într-un joc. Am păstrat-o pentru cercetare. Varianta conectată folosește închiderea economică și rezerva de stoc a lui Patrick. Protecția raftului gol testată separat a dat exact aceleași rezultate ca varianta de închidere în cele 20 de perechi.

Toate comparațiile folosesc 500 de tickuri, 20 de echipe, aceleași seeduri în pereche, rotație de locuri, două hărți și adversari derivați din profiluri reale. Clasamentele provin din simulator. Confirmarea pe infrastructura finală depinde de URL-ul pe care organizatorii urmează să îl comunice.

Pregătirea finalei include verificarea identității, un singur proces pe cont și server, așteptare prin SSE și pornire la licitație. Detalii în [ghidul de lansare](2026-12-06_final_apex_runbook.md). Datele complete sunt în [directorul de rezultate](20261206_apex_paired/).
