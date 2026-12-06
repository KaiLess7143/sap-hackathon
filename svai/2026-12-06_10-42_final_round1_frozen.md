# Versiuni fixate pentru prima rundă · 6 decembrie 2026

Pentru runda 1 folosim `apex_closeout`, bazat pe ultima strategie Patrick `222d43e`, cu optimizarea ultimei vânzări. Rezerva de stoc rămâne 1,07. Transportul REST experimental rămâne dezactivat. Modificările strategiei sunt încheiate pentru această rundă.

Revenirea folosește `apex`, al cărui fișier este identic octet cu octet cu versiunea Patrick `222d43e`. Astfel avem configurația originală, anterioară optimizărilor noastre. Backup-ul complet al repository-ului original este păstrat separat în `/home/jerry/spicerush-final/patrick-original`. Pachetul pentru lansare este în `/home/jerry/spicerush-final/round1`.

`releases/final-r1.json` identifică ambele modele. `releases/final-r1.sha256` verifică fișierele executate înainte de lansare. Pachetele fixate trebuie păstrate la commitul de release, fără pull între runde.

## Lansare

După primirea URL-ului final, se completează `SERVER` și `EXPECTED_TEAM`. Cheia se introduce la promptul ascuns sau prin `SPICERUSH_API_KEY`. Durata implicită este de 500 de tickuri și poate fi dată explicit conform organizatorilor.

```bash
cd /home/jerry/spicerush-final/round1
export SERVER='https://ADRESA-CONFIRMATA-DE-ORGANIZATORI'
export EXPECTED_TEAM='NUMELE-ECHIPEI-FINALE'
bash scripts/final_round.sh primary 500
```

Pentru revenire, după terminarea clientului rundei precedente, se folosește aceeași comandă cu `fallback`.

```bash
bash scripts/final_round.sh fallback 500
```

Lansatorul verifică identitatea și existența altui client pe același cont/server. Procesul așteaptă evenimentul AUCTION, inclusiv atunci când este pornit în timpul unui meci PLAYING. Alegerea pentru rundele 2 și 3 se face după rezultatele primei runde. O variantă cu stoc mai mic a crescut media, dar a pierdut o clasare top 7 pe setul separat de 40 de jocuri, deci rămâne doar în rezultatele de cercetare.

## Practice

Agentul de verificare urmărește un singur client Rival Leader pe Durlea. La 10:40 EET, serverul raporta `practice fixed`, PLAYING, tick 417. Clientul aștepta următoarea licitație. Jocul început la 10:26 a fost ratat deoarece reconectarea după blocaj a ajuns la ultima licitație. Validarea unui joc complet cu versiunea fixată rămâne în așteptarea unei noi runde pornite de organizator.
