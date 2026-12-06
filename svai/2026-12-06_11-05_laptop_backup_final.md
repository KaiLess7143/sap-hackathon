# Laptop de rezervă pentru finală · 6 decembrie 2026, 11:05 EET

Acest ghid se folosește dacă **calculatorul pe care rulează botul nostru** se oprește sau pierde conexiunea. Dacă doar sesiunea SSH se închide, verificați întâi dacă botul continuă în `tmux`; nu porniți simultan o a doua copie. Dacă **serverul organizatorilor** este indisponibil, laptopul de rezervă nu îl poate înlocui; așteptați restabilirea lui.

## Pregătire pe laptop, înainte de meci

Laptopul are nevoie de Git, Python 3.10+ și acces HTTPS la serverul final. Pe Mac sau Linux:

```bash
git clone --branch final-r1-laptop --depth 1 https://github.com/KaiLess7143/sap-hackathon.git spicerush-final
cd spicerush-final
python3 -m venv .venv
.venv/bin/python -m pip install 'numpy>=1.26' 'pyyaml>=6.0'
.venv/bin/python -m unittest bot.training.tests.test_final_apex_standby
```

`final-r1-laptop` este pachetul fixat; nu faceți `git pull` peste el. Lansatorul verifică fișierele din manifestul release cu SHA-256. Pe Linux folosește `sha256sum`, pe Mac `shasum`. Pentru acești boți nu este necesar CUDA sau PyTorch. Pregătiți mediul și țineți-l disponibil, dar **nu porniți botul de rezervă cât timp botul principal rulează**.

## Dacă se pierde sesiunea de pe calculatorul principal

1. Reconnectați-vă la calculatorul principal și verificați procesul/sesiunea `tmux` și logurile `runs/live/`. Un simplu logout SSH nu înseamnă că botul s-a oprit.
2. Dacă procesul principal s-a oprit, pregătiți pe laptop URL-ul HTTPS oficial, numele **exact** al echipei și numărul de tickuri. Folosiți cheia finală a acelei echipe, introdusă la promptul ascuns; nu o salvați în Git sau în comandă.
3. Dacă jocul este încă în LOBBY, porniți comanda normală de mai jos. Dacă este deja în AUCTION sau PLAYING, adăugați `resume` pentru a intra în runda curentă. `resume` verifică mai întâi `/teams/me` și `/game/state`; se oprește dacă runda este deja FINISHED.

```bash
cd spicerush-final
export SERVER='https://URL-OFICIAL-CONFIRMAT'
export EXPECTED_TEAM='NUMELE-EXACT-AL-ECHIPEI'
export PYTHON="$PWD/.venv/bin/python"
bash scripts/final_round.sh primary TICKURI
# Numai pentru o rundă deja începută, după oprirea clientului vechi:
bash scripts/final_round.sh primary TICKURI resume
```

Rulați **o singură** comandă, potrivită fazei. Lansatorul verifică identitatea și cere cheia fără ecou. Un al doilea flux SSE cu aceeași cheie înlocuiește fluxul vechi; nu deschideți simultan consola de joc sau alt bot cu acea cheie. Blocarea locală previne duplicatele pe același calculator, dar nu poate verifica automat un proces rămas activ pe alt calculator. Confirmați oprirea clientului vechi înainte de preluare.

## Dacă strategia principală nu merge

După terminarea rundei și ieșirea clientului, folosiți `fallback` în loc de `primary` pentru runda următoare:

```bash
bash scripts/final_round.sh fallback TICKURI
```

`primary` este `rule:apex_closeout`; `fallback` este `rule:apex` din versiunea originală Patrick. Ambele ignoră fișierele locale de ajustare a parametrilor. Nu schimbați strategia în mijlocul unei runde doar pe baza unui joc anulat de server la tick 0.

## Verificare și limitări

Pe calculatorul curent, hashurile, `sha256sum`, `shasum`, sintaxa Bash și cele 8 teste ale lansatorului au trecut. Codul este publicat pe `main` și tagul `final-r1-laptop`. Reluarea pe un laptop fizic și conectarea la serverul final nu pot fi testate până la primirea URL-ului, cheii și duratei oficiale. Dacă licitația s-a încheiat fără un magazin, conectarea târzie nu poate recupera calificarea. La reluare, botul reconstruiește starea din server, fără memoria procesului pierdut.

Conectarea respectă [manualul oficial](https://github.com/lmarsanu/SpiceRush/blob/main/docs/GAME_MANUAL.md): cheia în antetul `X-Api-Key`, `GET /teams/me` pentru identificare, `GET /game/state` pentru fază și `GET /stream` pentru evenimente.
