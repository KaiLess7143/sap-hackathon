# Plan — primul bot (MVP) + mediu de test

## 1. Arhitectura botului
- Limbaj: Go (reutilizăm stilul clientului din playbot)
- Module separate:
  - **Licitație**: liciteaza doar dacă valoare_estimată × factor_siguranță < buget_rămas;
    valoare estimată = euristică simplă (populație zonă / nr. concurenți din zonă)
  - **Aprovizionare**: cumpără de la cel mai ieftin furnizor disponibil,
    cantitate = consum estimat, fără optimizări fine încă
  - **Preț**: reservationPrice / 2, ajustat ±10% după stocul rămas

## 2. Mediu de test/observare
- Player Console local existent = vizualizare live (hartă + stare prin SSE)
- Script `run-match.sh`: pornește serverul, botul nostru, **și mai multe instanțe ale
  playbot-ului de referință** (câte team-key-uri seedate sunt disponibile local,
  de ex. 3-7 echipe rivale), ca să testăm într-un lobby plin, nu doar 1 vs 1
- Instanțele de referință pot avea parametri diferiți (`--bid-multiplier`, `--price-margin`)
  ca să simulăm stiluri de joc diferite (agresiv / conservator)
- Bot-ul nostru scrie deciziile (licitații, contracte, prețuri) într-un log text simplu

## 3. Split pe 2 laptopuri
- Schelet minim comun (structură foldere, client API: conectare + SSE + modele de date,
  fără strategie) — branch `bot/skeleton`, PR, merge rapid
- Laptop 1 → branch `bot/auction-strategy`: modulul de licitație
- Laptop 2 → branch `bot/supply-pricing`: aprovizionare + preț
- Lucrează independent pe fișiere diferite, se unesc în `main` pe rând
