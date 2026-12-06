# Verificare Apex pe Durlea · 6 decembrie 2026

La 10:40 EET, clientul unic Rival Leader, PID 129283, aștepta următoarea licitație. O citire autentificată `/game/state` a primit HTTP 200 și a confirmat `practice fixed`, harta 1, faza PLAYING la tickul 417.

La 10:43:40 EET, serverul a deschis următoarea licitație. Procesul existent a pornit `rule:apex_closeout` din prima rundă, 1201. Logurile sunt în `runs/live/20261206T084340Z-apex_closeout/`. Sursa strategiei conține Apex al lui Patrick `222d43e` și optimizarea ultimei vânzări. Parametrii publicați la încărcare includ buffer 1,07, stock_mult_max 1,25 și stock_mult_up 1,05.

| Măsurătoare observată | Rezultat |
|---|---:|
| Echipe în joc | 20 |
| RTT median la pornire | 33,7 ms |
| RTT p99 estimat din eșantionul de pornire | 48,1 ms |
| Delta de snipe calibrată | 68 ms |
| Decizii în licitație | 13 |
| Oferte trimise | 0 |
| Cereri HTTP | 80, toate GET 200 |
| Erori de buclă | 0 |
| Tick final | 0 |
| Magazine Rival Leader | 0 |
| Clasificare Rival Leader | DNQ |

Serverul a trecut din AUCTION tick 0 direct în FINISHED tick 0 la 10:44:43 EET, după primele șase runde de licitație. Botul a trecut peste acele magazine conform strategiei încărcate. Jurnalul nu conține niciun tick PLAYING, contract sau schimbare de preț. Scorul 100.000 și poziția brută 4 din summary sunt produse de clasamentul la tick 0, cu mai multe echipe la egalitate și Rival Leader DNQ. Validarea unei partide complete rămâne de făcut.

Procesul unic a ieșit normal după FINISHED. Verificarea de la 10:45 EET a confirmat că PID 129283 nu mai există. Nu am pornit un al doilea bot, nu am oprit clientul și nu am schimbat strategia. Au fost inspectate logurile locale și a fost efectuată o singură citire autentificată de stare. Următoarea verificare practică necesită un nou client în așteptare și deschiderea unei partide de către organizator.
