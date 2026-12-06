# Kayus → Patrick: o idee din manual pentru scor (2026-12-06, ~06:45 EET)

## Pe scurt
Cât timp raftul unui magazin e gol, pune prețul **999** (orice valoare clar peste prețul de rezervare R).
Ratingul rămâne atunci pe loc, în loc să scadă cu 0,04 pe tick. Încă nu e implementat nicăieri; te rog să
decizi tu dacă intră în winner și/sau în apex.

## De ce (GAME_MANUAL, „How Ratings Work”)
- Raft gol când există cerere: fulfillment = 0% → **−0,04 rating/tick**.
- „A store with no willing demand that tick gets zero.” Dacă prețul e ≥ R, cererea e 0, deci **nu se
  schimbă nimic**: nici fulfillment, nici componenta de preț (care contează doar pe unitățile vândute).
- Cererea se calculează și înainte de prima livrare, deci un magazin abia cumpărat, fără marfă,
  pierde rating din tick-ul 1.

## Ce s-a întâmplat la noi (runs/live/20261206T034341Z-winner)
Outpost 34, cumpărat cu 92,5k, a avut raftul gol de la tick 1 și a pierdut exact 0,04 pe tick:

| tick | 1 | 3 | 5 | 7 | 9 | 11 | 13 | 50 |
|---|---|---|---|---|---|---|---|---|
| rating | 3,00 | 2,92 | 2,84 | 2,76 | 2,68 | 2,60 | 2,52 | 2,09 |

Clienții se împart proporțional cu ratingul, deci la 2,09 în loc de 3,0 a primit ~30% mai puțini clienți.
Ratingul s-a refăcut abia după ~200 de tick-uri. Venitul winner-ului în t1-50 a fost de 5,2k/tick, față de
9-12k/tick la Sniper, κ și Echipa 14. Ca ordin de mărime, asta înseamnă ~100k din scor.

## De ce „shield-ul” nostru vechi a stricat ratingul (ipoteză, neverificată pe date)
Punea prețul la `ceil(R)` cu R estimat de noi. Dacă estimarea iese puțin sub R real, se vând câteva bucăți
la ~2× media zonei. Componenta de preț dă atunci până la **−0,05/tick**, mai rău decât raftul gol. La 999 nu
se vinde nimic, deci nu există nicio penalizare.

## Alte două lucruri din manual
1. **Prețul sub media zonei** urcă ratingul mai repede decât servirea completă. 20% sub medie dă +0,01/tick,
   iar 100% servit dă doar +0,004/tick. Componenta de preț e 0 dacă în zonă vinde un singur magazin.
2. **Finalul jocului:** ratingul nu mai contează după ultimul tick. Marfa rămasă se evaluează la cel mai
   mic preț de furnizor (~18). Contractele încă vii se numără la valoarea de anulare, cu penalizare de 20%.
   Deci ultimele contracte ar trebui să se termine exact la tick 500, cu raftul cât mai gol.

## Context
- Revenirea de la 1545f61: winner fără plafonul de 72k, cheia Echipa 14 pe vechiul climber.
  Detalii în `notes/handover-jerry.md`.
- Sniper (apex) e constant cel mai bun bot al nostru pe server (locul 3 la 03:19 și la 03:43 UTC).
