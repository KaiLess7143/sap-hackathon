# Context scurt pentru finală · 6 decembrie 2026, 10:56 EET

- **Așteptăm de la utilizator:** URL-ul HTTPS final, cheia API nouă, numele exact al echipei și numărul oficial de tickuri. Nu există încă o conectare la finală.
- **Pachet de rulat:** `/home/jerry/spicerush-final/round1`, commit `c6093a1`, tag `final-r1-locked`. Manifestul `releases/final-r1.sha256` trece. Nu faceți pull în acest worktree.
- **Runda 1:** `SERVER=... EXPECTED_TEAM=... bash scripts/final_round.sh primary TICKURI`; cheia se introduce la promptul ascuns. `primary` este `rule:apex_closeout` din Patrick `222d43e` plus optimizarea ultimului tick.
- **Rezervă:** între runde, după ieșirea clientului primary, aceeași comandă cu `fallback`; acesta este `rule:apex` cu sursa Patrick originală. Parametrii locali mutabili sunt ignorați (`SPICERUSH_FINAL_LOCKED_PARAMS=1`). Nu există comutare automată în mijlocul rundei.
- **Conectare:** `GET /teams/me` verifică identitatea, `GET /game/state` faza și datele jocului, `GET /stream` urmărește evenimentele. Cheia merge numai în `X-Api-Key`. Un al doilea SSE cu aceeași cheie înlocuiește fluxul botului.
- **Verificare:** 22 de teste relevante, sintaxa Bash, hashurile și `git diff --check` au trecut. Practice a verificat pornirea clientului, dar serverul a închis acel joc la tick 0; nu este o validare a unei partide complete.
- **Jurnale:** `svai/2026-12-06_10-46_final_connection_official.md`, `svai/2026-12-06_10-53_final_handoff_checklist.md`, `svai/2026-12-06_10-54_final_fallback_audit.md`.
