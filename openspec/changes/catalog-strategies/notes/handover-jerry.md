# Preluare pentru Jerry (și agentul lui): tot ce făcea agentul Claude al lui Kayus

Scris 2026-12-06 ~06:30 EET, commit 1f1d0f4. Freeze 08:00 EET, deadline ~11:00-11:30.
Agentul lui Kayus atinge limita: de acum continui tu. Citește și `CLAUDE.md`, `HANDOVER_KAYUS.md`.

## ACTUALIZARE 06:25 EET (1545f61): AM REVENIT, punctele 1 și 2 de mai jos NU mai sunt live
Jocul de la 04:14 UTC a mers foarte prost cu ambele schimbări:
- **winner (Echipa 13)**, cu plafonul de 72k, a pierdut toate magazinele bune (s-au vândut cu 77-95k).
  La ultima șansă plafonul a limitat și regula de urgență, așa că a plătit **72k pe un singur magazin cu o zonă**.
- **learner (Echipa 14)** a licitat „open”, a pierdut toate magazinele bune și a plătit **87,9k pe un singur
  magazin cu o zonă**.
- Sniper a luat 2 magazine (unul pe 2 zone) pentru 40k.

**Starea de acum:** winner e ca înainte (`first_max=1.0, keep=0`, deci fără plafon), iar cheia lui climber
joacă din nou vechiul `Climber`. Learnerul a rămas doar ca `rule:learner` și **nu se pune live**. Boții iau
codul singuri la jocul următor.

Lecții pentru viitor:
- Nu pune un plafon fix sub prețurile lobby-ului.
- Plafonul nu se aplică niciodată la ultima șansă.
- Licitația „open” nu merge pe serverul real.
- Simulatorul nu prinde nimic din toate astea.

## Pentru Codex: cum preiei tu boții (cheile)
Kayus vrea ca Codex să ruleze boții de pe mașina lui Jerry. Pașii:
1. `git pull --rebase origin main` (cel puțin 1545f61). Verifică încărcarea: comanda de la „Verificări
   rapide” trebuie să afișeze `['Winner', 'Climber', 'ApexBot']`.
2. **Kayus își oprește întâi terminalele** (Ctrl-C în cele 3 `play_stay.sh`). Aceeași cheie nu are voie să
   joace de pe două mașini deodată.
3. Pornește câte un terminal pentru fiecare bot, din rădăcina repo-ului:
   ```bash
   bash openspec/changes/catalog-strategies/real-field/play_stay.sh winner 500 "Echipa 14,Sniper"
   ```
   ```bash
   bash openspec/changes/catalog-strategies/real-field/play_stay.sh climber 500 "Echipa 13,Sniper"
   ```
   ```bash
   bash openspec/changes/catalog-strategies/real-field/play_stay.sh apex 500 Sniper
   ```
   Scriptul cere cheia echipei, ascunsă, o singură dată pe terminal: Echipa 13 la winner, Echipa 14 la climber,
   Sniper la apex. **Cheile le tastează Jerry sau Kayus. Agentul nu le scrie în fișiere, commituri, chat sau
   loguri.** (Se poate și `SPICERUSH_API_KEY=... bash play_stay.sh ...` direct în terminal, tot de un om.)
4. Fiecare terminal stă în lobby, joacă, apoi așteaptă singur jocul următor și încarcă la fiecare joc nou
   codul de pe disc. Logurile ajung în `runs/live/<timp>-<bot>/`. Dacă e nevoie de `caffeinate`, pe macOS
   scriptul îl folosește deja; pe Linux scoate-l.
5. Serverul: `https://sap-hackathon-2026.durlea.com` (implicit în script).

## Reguli de la Kayus (obligatorii)
- Răspunsuri în română, simplu. O întrebare primește un răspuns, nu o modificare. Acționezi doar la un „da” clar.
- Patrick e șeful („fă ce zice Patrick”).
- Commituri mici, direct pe `main`, **fără** linie Co-Authored-By sau atribuire AI. `git pull --rebase --autostash
  origin main` înainte de push. Niciodată `push --force`. Fișierele `.pt` nu intră în git.
- Cheile de echipă nu se scriu, nu se afișează, nu se comit. Le tastează Kayus în terminal.
- Boții live nu-i porniți/oprești tu; îi dai lui Kayus comanda.
- Pe serverul `svpc` nu intra și nu porni antrenări acolo fără aprobarea lui Kayus.
- **Boții live încarcă `bot/training/simulator/live_styles.py` (și `learner_bot.py`) din working tree la
  fiecare joc nou.** Orice modificare pe disc intră în jocul următor, deci fișierele nu trebuie lăsate
  niciodată stricate. Verifică întâi încărcarea (vezi „Verificări rapide”).
- Nu pune `git push` după `pytest | tail`: exitul e ascuns. Rulează testele separat.
- Ținta: cel puțin locul 7.

## Echipele noastre pe server
| nume pe server | bot | cum rulează |
|---|---|---|
| Echipa 13 | `rule:winner` (baza noastră) | `play_stay.sh winner 500 "Echipa 14,Sniper"` |
| Echipa 14 | `rule:climber` = **acum botul antrenat (LearnerLive)** | `play_stay.sh climber 500 ...` |
| Sniper | `rule:apex` (ApexBot al lui Patrick) | `play_stay.sh apex 500 Sniper` |

`openspec/changes/catalog-strategies/real-field/play_stay.sh BOT TICKS "echipe de evitat"`: stă în lobby,
joacă, așteaptă jocul următor. Cheia e cerută o dată (ascunsă). Logurile: `runs/live/<timp>-<bot>/`
(`decisions.jsonl`, `events.jsonl`).

## Ce e acum pe main
1. **Climber → botul antrenat** (ea88e89). `STYLES["climber"] = LearnerLive` (în `learner_bot.py` și la
   finalul `live_styles.py`). Folosește genele din `real-field/clones/results/learner.json`, prețul și
   marfa lui apex și licitația „open”. Prin `rival_names` nu supralicitează niciodată Echipa 13 sau Sniper.
   Vechiul climber e `climber_old`. **Nu a jucat încă pe serverul real**, deci urmărește prima licitație.
   - În simulare (10 jocuri × 20 de echipe): apex 1,20M, learner cu prețul arborilor 1,11M, **learner pus
     acum 0,96M**, winner 0,80M, climber vechi 0,79M.
   - Cu licitație snipe, learnerul n-a luat niciun magazin în simulator, de aceea e pe „open”.
   - Prețul din arbori (`price_mode=tree`) iese mai bine în simulare, dar arborii au văzut și jocul de test
     (posibilă scurgere) și n-au jucat pe server. De aceea e pus prețul lui apex.
2. **Winner: regulile de bani ale lui Sniper** (ea88e89). `Winner._cap` = `_cap_steps` (logica veche),
   apoi: primul magazin ≤ `first_max`=0,72 × 100k = 72k și se păstrează mereu `keep`=10k (5k doar la
   ultima șansă). Motivul e jocul de la 03:43 UTC:
   - winner a plătit 92,5k pe Outpost 34 (zone cu 3-4 magazine), a rămas cu 4k, raftul gol i-a dus ratingul
     la 2,09 la t50 și a terminat pe 13 (1,26M);
   - Sniper a plătit 53,6k + 36,3k, a păstrat 10k și a terminat pe 3 (1,90M);
   - climber a plătit 67k, a rămas cu 32k și a terminat pe 6 (1,63M);
   - prețurile de vânzare au fost aproape identice la toți trei.
   - `winner_lean` e doar un alias pentru `Winner`.
3. Restul parametrilor winner (Winner.CFG.update în `live_styles.py`):
   - preț: start_price 0,5127, under 0,0614, over 0,0558, target_rating 4,58, harvest 0,112;
     shield=False și shield_empty=False (shield-ul a distrus ratingul în jocurile reale); lift_step 0,005;
   - licitație: snipe live (fereastra 1500 ms, ultimul răspuns la 350 ms), top_n=3 (așteaptă un magazin de
     top dacă vine unul ≥1,5× mai bun), twin_frac 0,925, alike (hărți plate) 0,65;
   - al doilea magazin: dacă e slab, așteaptă (weak_second 0,6, weak_wait 10 + echipele fără magazin);
   - ultimul răspuns pe un magazin de top: citește amenințarea rivalilor din `team_profiles.json` (licitația
     maximă istorică a fiecărei echipe); own_teams nu sunt considerate amenințări.
4. Diana (scrisă de agy) e comisă așa cum a lăsat-o; nu e folosită live.

## Verificări rapide (rulează-le după orice modificare)
```bash
PYTHONPATH=. bot/training/.venv/bin/python -c "from bot.training.live_v6 import build_bot; print([type(build_bot('rule:'+n,1).primary).__name__ for n in ('winner','climber','apex')])"
```
Trebuie să afișeze `['Winner', 'LearnerLive', 'ApexBot']`. Încearcă și cu importul inițial al
`bot.training.simulator.learner_bot`, al `live_styles` sau al `rival_styles`: ordinea importurilor e circulară,
iar regulile sunt în try/except.
```bash
PYTHONPATH=. bot/training/.venv/bin/python -m pytest -q bot/training/tests --ignore=bot/training/tests/test_game_records.py
```
Rezultatul de acum: 201 teste trec și 3 eșuează. Cele 3 eșuau și înainte: `test_wrapped_rule_bots_are_not_worse`,
`test_v5_checkpoint_rejected_with_both_versions` și `test_games_match_golden`. `test_game_records` cere `matplotlib`.

## Ce te rog să faci (în ordine)
1. **Simulează rapid pe serverul local:** `rule:winner` (ea88e89) față de `rule:apex`, și `rule:climber`
   (learner) față de `rule:climber_old`, pe perechi cu același seed. Notează scorul final, banii după
   licitație, ratingul la t50/t200 și jocurile fără magazin. Rezultatele în `notes/jerry.md`.
2. **Urmărește primul joc real cu learnerul pe cheia Echipa 14.** Dacă rămâne fără magazin sau plătește
   aiurea, revenirea e o linie: în `live_styles.py` și `learner_bot.py`, `STYLES["climber"] = Climber`
   (sau Kayus pornește `play_stay.sh climber_old ...`).
3. **Reparații propuse, încă nefăcute** (cere-i lui Kayus un „da” pentru fiecare):
   - **Raft gol la început** (cea mai mare pierdere, ~100k din scor): winner are venit 5,2k în t1-50, față de
     9-12k la κ, Sniper și Echipa 14. Trebuie marfă imediat după licitație (contracte scurte pe ambele
     magazine) și o limită minimă de bani. `keep=10k` ajută deja.
   - Licitația cea mai mare se vede cu ~250 ms întârziere: folosește valoarea din răspunsul BID_TOO_LOW și
     relicitează.
   - Pauza de 500 ms între licitații dă 429 la 510 ms: adaugă rezervă (~+60 ms).
   - Alegerea după aglomerare: valoarea `Σ pop/n_stores` nu vede câte magazine vor fi deținute în zonă.
4. Ține `HANDOVER_KAYUS.md` la zi și împinge pe main după fiecare schimbare importantă.

## Ce a găsit analiza pe hărți plate (7 jocuri, 128 de echipe)
- Scorul final ≈ 100k − plătit + ~4k × puncte de valoare (puncte = Σ pop/n_magazine în zonă).
  Un punct de valoare face ~4k, iar 10k bani păstrați fac ~10k. **Punctele contează mai mult decât banii.**
- Greșeala de la 92,5k n-a fost prețul în sine, ci că au rămas 7,5k pentru un al doilea magazin slab (106
  puncte). Cea mai bună pereche sunt două magazine cu câte 2 zone, valoare 200-270 fiecare, fără zonă comună,
  cu un total ≤ 97k și un minim de ~3k bani rămași.
- **Harta plată** se recunoaște așa: `1 − v10/v1 ≤ 0,2` (a 10-a valoare aproape de prima), sau ≥ 10 magazine
  cu valoarea ≥ 0,85 × max. Pe ea, plafonul primului magazin ≈ 97k − prețul așteptat al celui de-al doilea:
  ~67k la început, până la ~85k spre final. Al doilea magazin nu e niciodată unul cu o zonă sub 150 puncte.
- Pe hărțile abrupte (un magazin clar superior), cine cumpără magazinul superior câștigă: cumpără-l, până la
  ~90k.
- Echipele care licitează puțin au câștigat doar când au strâns totuși ≥ 340 de puncte (κ: 244 pentru 9,4k;
  Erikobot 2: 244 + 166 pentru 12k; Sniper: 224 + 117 pentru 32k).
- Prețurile scad spre finalul licitației: magazinele cu 2 zone de 200+ puncte s-au vândut sub 30k în 6% din
  cazuri la început și în 24% din cazuri în ultima treime. Prețul depinde de câți rivali mai au ≥ 50k și mai
  puțin de 2 magazine: cu ≥ 9 astfel de rivali, aproape totul se vinde la 60-95k.
- La licitație, nicio caracteristică nouă nu prezice clienții mai bine decât valoarea simplă (Spearman 0,74).
  După licitație, ratingul contează cel mai mult: +10% rating aduce ~+13% clienți.

## Rezultatele jocurilor reale de azi (UTC)
- 02:03: winner pe 5.
- 03:19: winner 15, Sniper 3, climber 14.
- 03:43: winner 13, Sniper 3, climber 6.

Sniper (apex) e constant cel mai bun bot al nostru pe server.
