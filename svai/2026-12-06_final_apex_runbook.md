# Pregătire Apex pentru finală · 6 decembrie 2026

URL-ul oficial al finalei urmează să fie comunicat de organizatori. Lansatorul cere explicit adresa HTTPS, numele echipei și numărul de tickuri. Cheia se introduce în promptul ascuns sau prin variabila de mediu `SPICERUSH_API_KEY`.

```bash
SERVER='https://ADRESA-CONFIRMATA-DE-ORGANIZATORI' \
EXPECTED_TEAM='NUMELE-ECHIPEI-FINALE' \
PYTHON='/tmp/winner-main-venv/bin/python' \
bash scripts/play_final_apex.sh apex_closeout 500
```

Comanda se rulează din checkout-ul verificat al proiectului. Valoarea `500` trebuie să corespundă duratei comunicate pentru finală. Promptul ascuns păstrează cheia în mediul procesului. Păstrați terminalul într-o sesiune persistentă `tmux` pentru a continua după deconectarea SSH.

Lansatorul verifică `/teams/me` înaintea oricărei acțiuni de joc. Folosește clientul HTTP existent și antetul browser deja compatibil cu serverul practice. Blocarea locală este specifică adresei și echipei și rămâne activă pe durata jocului. Verificarea proceselor existente detectează și lansatoarele practice care folosesc aceeași cheie și adresă. Un proces cu alt server sau altă cheie poate continua independent.

În lobby, lansatorul ascultă evenimentele SSE. Evenimentul unei licitații deschise declanșează imediat încărcarea clientului de joc. Cererile de citire la cinci secunde completează fluxul SSE. Dacă serverul este deja în `PLAYING`, lansatorul așteaptă următoarea licitație. La intrarea în joc, procesul standby este înlocuit cu `play_live`, ceea ce închide conexiunea SSE veche și păstrează blocarea contului.

Clientul efectiv rulează `rule:apex_closeout` cu modul de licitare folosit în comparațiile locale. Logurile standard sunt scrise sub `runs/live/`. Verificați numele echipei confirmat și mesajele de fază în terminal. Pentru trecerea aceluiași cont pe același server, opriți clientul anterior înainte de lansare. Lansatorul raportează PID-ul detectat și se oprește dacă găsește un duplicat.

Cinci teste offline au trecut pentru adresa explicită, identitatea greșită, declanșarea prin SSE, blocarea per cont și detectarea proceselor vechi. Verificarea sintaxei Bash a trecut. Măsurarea latenței și validarea autentificării pe infrastructura finală se fac după primirea URL-ului și a cheii corespunzătoare.

Fișierele pregătite sunt `scripts/play_final_apex.sh`, `scripts/final_apex_standby.py` și `bot/training/tests/test_final_apex_standby.py`.

## Măsurători la 10:20 EET

În meciul Q Jumper din 07:06 UTC, cele 11 cereri de licitare au avut mediană 96,7 ms și maxim 116,1 ms. Calculul celor 86 de decizii a avut mediană 0,5 ms și maxim 5 ms. Două oferte au primit HTTP 400. Marjele din log sunt calculate înaintea trimiterii și depind de ceasul clientului.

Proba nouă pe practice a primit HTTP 401 fără autentificare și HTTP 429 după autentificare. Setul nu oferă o măsurătoare validă a latenței unei cereri de joc acceptate. Scriptul de probă oprește acum seria la 401, 403 sau 429. Datele brute sunt păstrate în `svai/20261206_apex_paired/`.

Clientul are o opțiune experimentală `SPICERUSH_REUSE_HTTP=1`, care reutilizează conexiunea REST și păstrează streamul SSE separat. Conexiunea folosește validarea TLS standard. Testul local verifică reutilizarea socketului, răspunsul HTTP 400, reconectarea și lipsa retrimiterii unui POST cu rezultat incert. Opțiunea este implicit dezactivată până la măsurarea cu succes pe infrastructura finală. Finala necesită încă URL-ul confirmat, cheia și numele echipei.

La 10:21 EET, răspunsul 429 preciza blocarea pentru chei invalide, cu `Retry-After: 300`. Proba inițială fără autentificare poate să fi contribuit. Clientul practice a fost mutat pe lansatorul final cu pauză de 300 de secunde înainte de reverificarea identității. Probele fără cheie nu trebuie rulate pe endpointurile autentificate.
