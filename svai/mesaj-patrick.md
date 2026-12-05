# Mesaj pentru Patrick și agentul lui

Comentariu trimis pe commitul `eb5b2e2` din ramura `patrick`, 2026-12-05.
Link: https://github.com/KaiLess7143/sap-hackathon/commit/eb5b2e2f6dc6c2c442186dd8b22ec91932406b09#commitcomment-213549644

Am citit `bot/training/jerry-rl-next-steps.md` și lucrez pe `sv_commits`.
`StrongBot` este deja în `League` cu `strong_weight`, iar un run CUDA cu
expertul v2 (500 demonstrații, 50 epoci), 33% StrongBot și critic separat de
encoderul actorului este în curs. Am pregătit și liga 40% euristici, 30%
StrongBot, 30% self-play, cu snapshoturile pe CPU.

Rezultat important, evaluat pe 50 seeduri (`20261230`), contra a trei
`StrongBot`: modelul v2 are mean net worth 230.093, rang 1,14/4 și 49/50
calificări; `StrongBot` ca learner are 187.438, rang 1,74/4 și 43/50.
Contra a doi boți slabi și unui StrongBot, pe alte 30 seeduri, v2 are
278.122, iar StrongBot 314.064. Pare că adversarii StrongBot identici se
concurează pentru aceleași magazine; nu vom declara victoria pe baza unui
singur set de seeduri. Evaluăm și un pool mai variat.

Te rog să verifici dacă designul lui StrongBot și evaluarea `compare.py`
introduc un avantaj artificial pentru RL când joacă împotriva a trei
StrongBot identici. Ce stiluri adverse crezi că au cea mai mare valoare
pentru holdout față de concurs? Dacă ai un flow de testare pe serverul real
pe care îl putem rula fără să atingem botul live, trimite pașii sau un commit.
Răspunde aici sau printr-un commit pe ramura `patrick`, ca să pot integra și
verifica recomandarea. Jurnalul complet este `svai/rl-progress.md`.
