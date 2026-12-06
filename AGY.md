# AGY: preluare rapidă (SpiceRush, SAP hackathon)

Pentru agentul `agy`, dacă agentul Claude al lui Kayus ajunge la limită, și pentru lucru în paralel.
Actualizat: 2026-12-06 03:36 EET. Freeze 08:00, deadline ~11:00-11:30.

**Citește întâi:** `CLAUDE.md` (reguli git/OpenSpec), apoi
`openspec/changes/catalog-strategies/HANDOVER_KAYUS.md` (stare completă, comenzi, ce urmează).

## Reguli de la Kayus
- Răspunde în română, simplu și clar. O întrebare primește răspuns, nu o modificare.
- Nu porni, nu opri și nu schimba nimic fără un „da” clar de la Kayus.
- Commituri fără „Co-Authored-By” sau atribuire AI. Niciodată `push --force`. `git pull --rebase` înainte de push.
- Cheile de echipă nu se scriu nicăieri. Le introduce Kayus.
- Boții live îi pornește/oprește Kayus. Aceeași cheie nu joacă de pe două mașini.
- Pe serverul svpc nu intri decât dacă îți cere Kayus direct. Accesul agentului Claude acolo a fost blocat.
- Simulatorul nu prezice jocurile reale; nu promite scoruri.

## Pe scurt, acum
- `winner` nou (snipe 0,7 s; 89k/95k) e pe `main`, **neverificat pe serverul real**.
- Boți porniți în terminalele lui Kayus: winner, climber, apex (intră singuri în jocul următor).
- Antrenare pe laptop (bot cu 58 de parametri), gata pe la 05:00; rezultat în
  `openspec/changes/catalog-strategies/real-field/clones/results/learner.json`.
- Jerry: colaborare prin `openspec/changes/catalog-strategies/notes/` (`kayus-catre-jerry.md` / `jerry.md`).

## Împărțirea cât lucrăm în paralel
Agentul Claude lucrează în checkoutul de pe laptop și deține: `bot/training/simulator/live_styles.py`,
`learner_bot.py`, `tree_bot.py`, `real-field/clones/`, `HANDOVER_KAYUS.md`, `AGY.md`.

`agy`: lucrează în fișiere noi (sau în clona lui) și își scrie notele în
`openspec/changes/catalog-strategies/notes/agy.md`. Taskuri libere:
1. Analiza jocului 20 (`real-field/logs/`): ce au făcut primele 5 echipe față de noi (licitație, preț, contracte).
2. Adversari simulați care reacționează la noi (fișier nou, nu în `clones.py`).
3. Dacă îi cere Kayus: winner mereu pornit pe un server cu `real-field/play_server.sh`
   (pașii sunt în HANDOVER; cheia o scrie Kayus).

Dacă preiei fiindcă Claude s-a oprit: urmează „Ce urmează” din HANDOVER_KAYUS.md.
