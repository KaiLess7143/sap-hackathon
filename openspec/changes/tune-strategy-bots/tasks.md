Owner: Kayus (KaiLess7143) și agentul lui. Fișiere pe care le poate atinge acest change:
`bot/training/param_mlp.py`, `bot/training/tune_es.py`, `bot/training/simulator/map_gen.py`,
`bot/training/rival_memory_features.py`, `bot/training/notebooks/tune_strategy_bots.ipynb`,
`bot/training/tuned/`, `bot/training/tests/test_param_mlp.py` și tot ce e sub
`openspec/changes/tune-strategy-bots/`. Boții înșiși se scriu în `rival_styles.py`, prin `catalog-strategies`
(același owner).

## 1. Bază (până la 21:00 EET)

- [x] 1.1 `param_mlp.py`: `ParamSpace` (nume, lo, hi, default, tip), `ParamMLP` recurent în numpy (forward cu stare `h`, `reset()` la început de joc, flat get/set, init = default-uri, save/load JSON)
- [x] 1.2 `TunableBot(StrongBot)` în `rival_styles.py`: `PARAM_SPACE`, `features(engine)` (D3), `self.p(name)`, comandă ≤ capacitatea liberă a furnizorului
- [ ] 1.3 Măsoară timpul unui joc cu 20 de echipe pe engine-ul din `main` (50 și 200 de tick-uri); scrie cifra în `design.md` D7
- [ ] 1.4 Boții 1, 2, 4, 6, 11, 13 din D1; push imediat

## 2. Restul boților, memoria și hărțile (până la 22:00 EET)

- [ ] 2.1 Boții 3, 5, 7, 8, 9, 10, 12, 14, 15
- [x] 2.2 `rival_memory_features.py`: feature-urile 17–29 din D3/D10, peste `PublicMemory` și memoria per `teamName` din `define-agent-interface`; aceeași dimensiune pentru orice număr de echipe
- [x] 2.3 `map_gen.py` (D11): generează snapshot în formatul serverului → `load_runtime_map`; validare că fiecare hartă e jucabilă (fiecare magazin are zonă, capacitatea furnizorilor > 0)
- [ ] 2.4 `test_param_mlp.py`: MLP-ul inițial dă exact default-urile, cu orice `h`; save/load păstrează ieșirea; feature-urile nu conțin id-uri sau valori absolute ale hărții; fiecare bot trece smoke test-ul din `catalog-strategies` 2.3, și pe 20 de hărți random

## 3. Tuning (până la 22:30 EET)

- [x] 3.1 `tune_es.py`: faza A (CMA-ES pe bias-uri), faza B (OpenAI-ES antitetic), fitness D5, common random numbers, `Pool(os.cpu_count())`, checkpoint după fiecare generație, `--bots`, `--round`, `--resume`
- [x] 3.2 Liga D6: serii de 3 jocuri diferite (D5): hartă și setări noi la fiecare joc (Default în 20%), aceleași nume de echipe, dar adversari care își păstrează stilul, își perturbă parametrii sau își schimbă stilul (60/25/15%), 0–15% echipe care ies și 0–15% care intră; memoria între jocuri salvată/încărcată în serie; hold-out exclus
- [ ] 3.3 Probă locală: 2 generații din faza A pe 2 boți, fără erori
- [ ] 3.4 Notebook Colab: clone cu `GH_TOKEN` din Secrets, `pip install`, montare Drive, rulare cu `--bots` pe 5 boți, reluare din checkpoint

## 4. Rulări pe Colab (22:30–01:15 EET)

- [ ] 4.1 Runda 1: 3 notebook-uri × 5 boți
- [ ] 4.2 Runda 2, contra versiunilor din runda 1
- [ ] 4.3 Validare A vs B pe 200 de jocuri cu seed-uri ≥ 10.000, raportat separat pe Default și pe hărți random nevăzute; exportă câștigătorul în `tuned/<bot>.json`

## 5. Predare (până la 01:45 EET)

- [ ] 5.1 `results.md` în acest folder: pentru fiecare bot, percentila medie, CVaR, rata DNQ și net worth-ul mediu, netunat vs tunat, cu interval 95%
- [ ] 5.2 Notă în `openspec/changes/catalog-strategies/notes/kayus.md` pentru Patrick: unde sunt ponderile și ce s-a câștigat
- [ ] 5.3 Clasamentul boților tunați pe hold-out, prin `evaluate-candidates` (Jerry); cel mai bun e candidatul de rezervă din `PIPELINE.md`

Notă: bifele de mai sus înseamnă cod scris, încă nerulat. Vezi „Implementare” în `design.md`.
