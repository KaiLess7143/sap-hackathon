# Panou live pentru finală · 6 decembrie 2026, 11:32 EET

Am pornit un panou web local, formatat pentru jocul **UPBeee**. Afișează faza și tickul, net worth, numerarul, rangul între cele 20 de echipe, magazinele cu zonele lor, un grafic al averii și ultimele acțiuni HTTP. Se actualizează automat la două secunde.

Panoul citește exclusiv fișierele din `runs/live/20261206T091724Z-apex_closeout/`. Nu folosește cheia API, nu face cereri către serverul organizatorilor și nu deschide un al doilea flux SSE. Rulează separat de bot în sesiunea `tmux` **`spicerush_dashboard`**, pe `127.0.0.1:8787`.

## Deschidere de pe laptop

Într-un terminal de pe laptopul tău, creează un tunel SSH către svpc:

```bash
ssh -N -L 8787:127.0.0.1:8787 jerry@aimachinev1.tail989fb2.ts.net
```

Lasă terminalul de tunel deschis și accesează **http://localhost:8787** în browserul laptopului. Dacă ai deja un tunel către svpc, poți adăuga această redirecționare în sesiunea ta SSH. Nu este necesar să folosești cheia API în browser.

## Stare la pornire și oprire

Proba locală a primit HTTP 200 pentru pagină și `/api/status`. La tickul 203, botul era în PLAYING, avea două magazine și procesul jocului era activ. Panoul folosea aproximativ 24 MB RAM și 0,6% CPU în măsurătoarea inițială; logul de erori al botului era gol. Am păstrat panoul pornit deoarece nu a arătat interferențe.

Pentru a verifica sau opri **doar panoul**, fără a opri botul:

```bash
tmux capture-pane -pt spicerush_dashboard -S -20
tmux kill-session -t spicerush_dashboard
```

Codul panoului este `scripts/live_match_dashboard.py`. Procesul jocului rămâne în sesiunea separată `spicerush_final_r1`.

Actualizare 11:44 EET: prima partidă s-a încheiat. Panoul urmărește acum automat directorul de loguri al pachetului Apex v2 pentru partida următoare și va schimba afișajul când apar noile loguri. Clientul nou este în sesiunea `spicerush_final_r2`.
