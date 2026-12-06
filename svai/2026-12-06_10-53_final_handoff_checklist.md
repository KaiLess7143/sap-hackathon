# Checklist finală și trecere la rezervă · 6 decembrie 2026, 10:53 EET

## Înainte de runda 1

1. Obținem de la organizatori URL-ul HTTPS, cheia API, numele **exact** al echipei și numărul de tickuri. Confirmăm că echipa apare în roster. Nu reutilizăm cheia practice.
2. În `/home/jerry/spicerush-final/round1`, rulăm `sha256sum -c releases/final-r1.sha256`. Lansatorul face automat aceeași verificare înainte de conectare.
3. Pornim **un singur** `bash scripts/final_round.sh primary TICKURI` cu `SERVER` și `EXPECTED_TEAM` setate. Cheia se introduce la promptul ascuns. `GET /teams/me` trebuie să confirme `teamName` exact; altfel lansatorul se oprește. `GET /game/state` și `GET /stream` urmăresc faza până la licitație.
4. Nu deschidem alt bot sau consola cu aceeași cheie. Serverul permite un singur flux SSE per echipă; un flux nou îl înlocuiește pe cel vechi. Monitorizăm logurile existente sau folosim o cheie Spectator separată.

## Dacă varianta `primary` eșuează

1. Verificăm rezultatul rundei în `runs/live/`: calificare (cel puțin un magazin), cash/net worth, erori HTTP și tick final. Un joc anulat la tick 0 nu demonstrează că strategia a eșuat; proba practice din 10:43 a avut această situație.
2. Trecem la `fallback` **între runde**, după ce procesul `primary` a ieșit. Verificăm că nu mai există client pentru același URL și cont. Blocarea locală din lansator respinge suprapunerea.
3. Păstrăm același URL, cont și durata confirmată, apoi rulăm `bash scripts/final_round.sh fallback TICKURI` din același pachet. `fallback` încarcă `rule:apex`, versiunea originală Patrick, fără optimizarea de final. Nu facem `git pull` peste pachetul fixat.

Comutarea nu este automată în mijlocul unei runde: nu poate recupera o licitație deja ratată. Decizia pentru următoarea rundă se ia din rezultatul observat. La verificarea de acum, hashurile lansatorului trec, iar clientul `play_live` se închide la faza `FINISHED`; serverul final nu a fost accesat.

Actualizare 10:56 EET: pachetul de folosit este `final-r1-locked` (`c6093a1`). Varianta `fallback` ignoră fișierele mutable `runs/live-params/*.json` prin blocarea din lansator; sursa Apex rămâne identică cu Patrick `222d43e`.
