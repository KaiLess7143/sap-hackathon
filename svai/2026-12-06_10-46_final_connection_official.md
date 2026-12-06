# Conectarea la finală · 6 decembrie 2026, 10:46 EET

## Surse oficiale

- [Game Manual](https://github.com/lmarsanu/SpiceRush/blob/main/docs/GAME_MANUAL.md), secțiunile „Your Team and API Key”, „Phases”, „LOBBY” și „AUCTION”.
- [README și referința API](https://github.com/lmarsanu/SpiceRush), secțiunile „Team API keys” și „REST API quick reference”.

Organizatorii furnizează URL-ul HTTPS și cheia echipei; nu există înscriere prin API. Cheia se trimite în antetul `X-Api-Key` pentru REST și SSE, niciodată în URL. `GET /teams/me` identifică echipa în LOBBY; `GET /game/state` dă faza, harta și setările licitației; `GET /stream` transmite evenimentele. Conectarea înainte de licitație este necesară pentru a putea licita în toate rundele. Harta, ordinea licitațiilor și durata jocului pot fi diferite de practice.

Serverul permite un singur flux SSE per identitate. Un al doilea client cu aceeași cheie înlocuiește fluxul botului. Monitorizarea se face din logurile clientului sau cu o cheie Spectator separată, dacă organizatorii o oferă. Nu se deschide consola de joc cu cheia botului cât timp botul joacă.

## Pachetul verificat

Runda 1 este fixată la commitul `c09d45a` în `/home/jerry/spicerush-final/round1`, etichetă `final-r1-c09d45a`. `sha256sum -c releases/final-r1.sha256` a trecut la 10:45 EET. `primary` este `rule:apex_closeout` din ultima versiune Patrick plus închiderea ultimei vânzări. `fallback` este `rule:apex`, versiunea originală Patrick. Transportul REST experimental rămâne dezactivat.

Lansatorul `scripts/final_round.sh` cere URL HTTPS, numele exact al echipei și numărul de tickuri. Cere cheia printr-un prompt ascuns dacă `SPICERUSH_API_KEY` lipsește. Verifică `GET /teams/me` înainte de joc, apoi așteaptă licitația în lobby. La începerea licitației, procesul de așteptare este înlocuit de clientul de joc, astfel încât nu rămân două fluxuri SSE. Blochează pornirea unui al doilea client pentru aceeași adresă și echipă pe acest calculator.

```bash
cd /home/jerry/spicerush-final/round1
export SERVER='https://URL-OFICIAL-CONFIRMAT'
export EXPECTED_TEAM='NUMELE-EXACT-AL-ECHIPEI'
bash scripts/final_round.sh primary 500
```

`500` este doar valoarea pregătită; se folosește durata confirmată pentru finală. Cheia nu se pune în comandă, fișiere Git sau loguri. Dacă prima rundă arată o problemă a strategiei, se poate rula `fallback` după oprirea clientului precedent, între runde.

## La primirea accesului

1. Primim URL-ul final HTTPS, cheia API, numele echipei și durata oficială în tickuri. Confirmăm cu organizatorii că echipa este în roster.
2. Pornim `primary` în terminal persistent. Verificăm identitatea din răspunsul `/teams/me` și faza din `/game/state` înainte de licitație. Nu facem cereri fără cheie; serverul practice a aplicat anterior o pauză de 300 de secunde după probe cu autentificare invalidă.
3. Urmărim logul clientului, achiziția unui magazin și net worth pe durata rundei. Alegem separat strategia pentru rundele 2 și 3 din rezultatele reale.

La 10:46 EET, URL-ul final, cheia finală, numele exact al echipei și configurația finalei nu sunt încă disponibile. Nu a fost făcută nicio conectare la serverul final. Proba practice de pe Durlea a folosit un cont separat; jocul a fost închis de server în faza AUCTION, fără tickuri PLAYING.
