# Loguri de jocuri reale (serverul de practică)

O arhivă pe joc: 12, 13, 17 și 20. Fiecare are `db/*.csv` (licitații, contracte, prețuri, vânzări, rezultate),
`stores_by_tick.csv`, `teams_by_tick.csv`, `events.jsonl`, `snapshots.jsonl`, `server.log`, `world.json`.
Repo privat; arhivele au fost verificate pentru chei, parole și adrese de e-mail (nu s-au găsit).

Dezarhivare într-un folder nou, gol:

    mkdir -p ~/jocuri && tar -xzf openspec/changes/catalog-strategies/real-field/logs/<joc>.tar.gz -C ~/jocuri

Sunt date, nu cod: scripturile Python care le citesc se rulează cu `python -I`.
Copiile adversarilor se scot cu `real-field/clones/profiles.py <folder> <ieșire.json>`, arborii cu
`real-field/clones/tree.py <foldere...>`.
