# Winner de rezervă din jocurile reale Durlea · 6 decembrie 2026, 12:06 EET

## Rezultatul ales

Logul `/tmp/sap-main-queue/runs/live/20261206T003605Z-winner/` este de la `https://sap-hackathon-2026.durlea.com`, echipa **Echipa 13**, bot `rule:winner`. Serverul a închis jocul la tickul **500/500**. Leaderboardul final din `events.jsonl` indică **locul 4/19**, net worth **2.283.991**, numerar **2.282.137** și venituri **5.910.173**. `summary.md` confirmă `finished`, 0 erori de buclă și 4 oferte trimise. Aceasta este cea mai bună rundă completă de 500 de tickuri observată printre logurile Winner inspectate din acel director.

Runul `20261206T025608Z-winner` a încheiat pe **locul 3/19**, cu **689.367**, dar serverul a trecut la FINISHED la tickul **160** deși clientul fusese configurat pentru 500. Este rezultat real Durlea, însă jocul a fost mai scurt și nu este reperul ales pentru backup. Rezumatele de la tick 0 sau din procese întrerupte pot afișa ranguri înșelătoare.

## Proveniență și configurare

La pornirea rundei alese, 02:36 EET, reflogul worktree-ului care a produs logurile arată `0ce0417` ca ultimul checkout/commit local, până la următoarea actualizare de la 04:38 EET. Checkoutul exact este păstrat în `/home/jerry/spicerush-final/winner-durlea-rank4-0ce0417`. Nu există un hash Git înscris în logul jocului, deci această atribuire se bazează pe cronologia reflogului și poate omite eventuale modificări locale necomise de atunci.

`events.jsonl` înregistrează `--playing-ticks 500`, `--no-snipe` și `--avoid-teams='Echipa 14'`; opțiunea `--team` era goală, dar răspunsul `/teams/me` confirmă **Echipa 13**. `play_live.py` din `0ce0417` nu avea suport pentru `--params-file` sau încărcare automată de override-uri. Fișierul sursă Winner `bot/training/simulator/live_styles.py` are SHA-256 `8dd8dc8135ab2e09fda7af52645336fb37207cae598379c32c8bd7f198444365`.

## Pachetul pregătit pentru folosire ulterioară

`/home/jerry/spicerush-final/winner-durlea-rank4-adapted` conține **același fișier Winner octet cu octet** din `0ce0417`, dar folosește clientul și lansatorul final întărite din `0244d1c`. `scripts/final_round.sh primary` selectează `rule:winner` și verifică `releases/final-winner-durlea.sha256`; parametrii mutabili sunt dezactivați. Este pregătit **offline**. Niciun proces Winner nu a fost conectat sau pornit pe serverul oficial.

Verificări: manifest SHA-256, sintaxa Bash, 13 teste ale clientului/lansatorului actual, testul original al stilurilor din `0ce0417` și un joc fals complet cu `rule:winner` au trecut. Testele recente pentru o versiune Winner ulterioară nu sunt aplicabile sursei vechi și eșuează la regulile schimbate; nu au fost folosite drept dovadă pentru acest pachet. Pachetul nu reproduce exact adaptorul HTTP din 2026-12-06 02:36, iar `--avoid-teams='Echipa 14'` nu are echivalent relevant pe rosterul final actual.

După terminarea procesului Apex actual, comanda pregătită este:

```bash
cd /home/jerry/spicerush-final/winner-durlea-rank4-adapted
SERVER='https://desert-planet.e1a3f24.kyma.ondemand.com' EXPECTED_TEAM='UPBeee' bash scripts/final_round.sh primary 500
```

Cheia se introduce numai la promptul ascuns. Nu rulați această comandă cât Apex folosește aceeași echipă; un al doilea stream SSE ar înlocui conexiunea curentă.

## Handoff programat · 12:08 EET

Pachetul este fixat la commitul `f47ca16`, tag `final-winner-durlea-rank4-0ce0417`, și a fost publicat separat pe GitHub. Un proces de așteptare din sesiunea `tmux` **`spicerush_winner_handoff`** urmărește PID-ul Apex `137858` și logul lui de final. Nu face cereri către server și nu deschide SSE cât Apex joacă. Cheia deja autorizată este preluată în memorie din procesul Apex, fără afișare sau fișier.

După ce procesul Apex iese cu `outcome: finished`, handoff-ul așteaptă un nou LOBBY/AUCTION prin citiri REST, apoi lansează `scripts/final_round.sh primary 500` din pachetul Winner. Lansatorul reverifică identitatea și manifestul înainte de conectare. Dacă Apex iese fără final de joc valid sau următorul joc ajunge la PLAYING înaintea handoff-ului, procesul se oprește în loc să suprapună doi boți. La 12:08 EET, Winner **nu este conectat**; Apex este singurul client live.

Panoul local de la `http://127.0.0.1:8787` urmărește acum și directorul Winner. Selectează jocul după timestampul UTC din numele logului, astfel încât fișierele istorice copiate în worktree-ul Winner să nu înlocuiască afișajul partidei Apex curente.
