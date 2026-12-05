# Cercetare strategică SpiceRush

Ordinea de citire:

1. [00-CUM-FUNCTIONEAZA-JOCUL.md](00-CUM-FUNCTIONEAZA-JOCUL.md) — mecanica jocului, verificată pe cod și pe server.
2. [STRATEGII.md](STRATEGII.md) — cele 13 strategii, în ordinea importanței, cu cifre și etichete de legalitate.

Materialul de lucru din spate:

| Fișier | Conținut |
|---|---|
| [01-auction-and-store-valuation.md](01-auction-and-store-valuation.md) | licitație, valoarea magazinelor, monopol vs zonă mare |
| [02-pricing-and-rating.md](02-pricing-and-rating.md) | preț optim, rating, scut, dumping |
| [03-supply-and-scoring.md](03-supply-and-scoring.md) | contracte, coadă, ciclul de rambursare, cash, scor final |
| [04-code-audit-and-live-tests.md](04-code-audit-and-live-tests.md) | audit Java + teste pe serverul real (PASS/FAIL) |
| [05-opponents-and-tournament.md](05-opponents-and-tournament.md) | log-urile meciului LLM, arhetipuri de rivali, harness de turneu |
| [06-champion-ablation.md](06-champion-ablation.md) | designul strategiei campion (rezultatele sunt în `scripts/champion/results/`) |
| [debate/](debate/) | criticii: licitație/valoare (A), preț/aprovizionare (B), legalitate/robustețe (C) |
| [scripts/](scripts/) | toate scripturile; simulările rulează pe simulatorul din branch-ul `fix/real-game-simulator` (PR #13) |
