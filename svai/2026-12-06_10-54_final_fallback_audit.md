# Auditul variantei de rezervă pentru finală · 6 decembrie 2026, 10:54 EET

## Ce este verificat

- Pachetul fixat `/home/jerry/spicerush-final/round1` este la commitul `c09d45a` și are stare Git curată. Verificarea `sha256sum --quiet -c releases/final-r1.sha256` a trecut.
- `scripts/final_round.sh primary` selectează `rule:apex_closeout`; `fallback` selectează `rule:apex`. Ambele trec prin același client live și forțează transportul REST validat (`SPICERUSH_REUSE_HTTP=0`). Sintaxa ambelor scripturi Bash trece `bash -n`.
- `bot/training/simulator/apex_bot.py` are SHA-256 `340290c67144ada0b0acb8a43de52ea6280d235380052fcfe99a4ab14abd5930`, identic cu fișierul de la commitul Patrick `222d43e`. Registrul de strategii indică efectiv `apex → ApexBot` și `apex_closeout → ApexCloseout`. Configurația moștenită `CFG` este aceeași; modificarea din `ApexCloseout` privește doar decizia de pe ultimul tick. Nu există un `runs/live-params/apex.json` în pachet acum.
- Lansatorul verifică identitatea, blochează clientul duplicat pentru aceeași adresă și echipă și așteaptă o nouă licitație. Comutarea la fallback este posibilă **după ieșirea clientului din runda curentă**, înaintea următoarei licitații. Nu este o schimbare automată în mijlocul unei partide.

## Risc de rezolvat înaintea lansării

`bot/training/play_live.py` apelează `apply_live_params` pentru orice bot, iar `bot/training/live_params.py` citește automat `runs/live-params/apex.json` pentru `rule:apex` dacă fișierul există. Acest fișier este în afara manifestului hash al pachetului. Prin urmare, o configurare adăugată ulterior ar putea schimba parametrii variantei de rezervă fără să invalideze verificarea release. În acest moment fișierul nu există, deci fallback-ul pornește cu parametrii originali. Înainte de lansarea finală, trebuie verificată din nou absența fișierului sau dezactivată explicit încărcarea lui pentru fallback.

Ambele moduri primesc `--no-snipe` din lansator; asta setează modul de licitare live deschis prin adaptorul comun. Afirmația „original Patrick” se referă la **sursa și configurația Apex**, nu la o lansare manuală fără argumentele adaptorului.

Nu am pornit niciun client și nu am făcut cereri către server. URL-ul și cheia finală rămân de primit.

## Rezolvare · 10:56 EET

Riscul de mai sus a fost rezolvat după audit. `scripts/final_round.sh` setează `SPICERUSH_FINAL_LOCKED_PARAMS=1`, iar `apply_live_params` ignoră atât fișierul automat, cât și o cale explicită când acest mod este activ. Testul nou verifică faptul că un fișier cu parametri diferiți nu schimbă configurația Apex. Pachetul actual este commitul `c6093a1`, etichetat `final-r1-locked`, cu hashuri actualizate și 22 de teste relevante trecute. Eticheta veche `final-r1-c09d45a` rămâne istorică; pentru finală se folosește `final-r1-locked`.
