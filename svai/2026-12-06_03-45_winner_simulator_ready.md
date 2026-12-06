# Evaluator Winner pe profile din jocuri reale — 2026-12-06 03:45 EET

## Obiectiv

Pregătesc o simulare contrafactuală rapidă pentru a compara setările Winner pe aceleași seed-uri și în aceleași câmpuri. Folosim profilele de adversari și hărțile extrase din înregistrările reale; simulatorul nu pretinde că redă exact ofertele originale sau traficul de rețea.

## Ce am făcut

- Am corectat gruparea rezultatelor astfel încât câmpul `game20` să fie inclus în raport, nu doar acceptat ca argument.
- Am actualizat descrierea evaluatorului pentru a preciza că profilele jocului 20 sunt citite din arhiva brută comisă în repo.
- Am extins cererea Colab: 20 de seed-uri × 4 variante × 10 câmpuri = 800 de partide contrafactuale, dintre care patru câmpuri sunt pentru validare (`game13`, `rich`, `poor`, `game20`).
- Raportul colectat conține net worth mediu și median, rang, calificare, top 3, magazine și rangul valorii lor, bani cheltuiți la licitație, venituri, rafturi goale la finalul tick-ului și momentul ofertelor câștigătoare.

## Ce urmează

1. Commit și push pe branch-ul PR #16, după verificarea diferențelor.
2. Cererea trebuie să ajungă pe `main` pentru a fi preluată de runnerul Colab.
3. După rulare, citesc raportul și compar diferențele pereche față de Winner curent. Dacă rularea nu încape în limita de 30 de minute, micșorăm numărul de seed-uri în cerere și rerulăm.

## Actualizare KaiLess — commit `3130ef1`

Am verificat și ultimul handover de pe `main`. KaiLess a notat că Winner a plătit 95.000 pentru magazinul valoros în jocul live de la 03:38, iar bucla botului a avut pauze de până la 10 secunde și a ratat câteva sniping-uri. Schimbările posibile la comportamentul live sunt încă neaprobate, deci nu le-am făcut. Testul nostru compară plafonul actual și variantele de plafon, dar simulatorul nu poate valida latența reală a buclei.

## Limite cunoscute

- Acestea sunt comparații aproximative în simulator; valorile absolute nu garantează același net worth pe server.
- Sniping-ul de 700 ms este aproximat în pași virtuali de 250 ms; timpul real de sosire al ofertei nu este verificat.
- Nu am pornit local teste sau simulări; `openspec/RUNS.md` cere ca execuția să se facă prin Colab.

## Stare

- Branch: `codex/real-game-winner-research`
- PR: [#16](https://github.com/KaiLess7143/sap-hackathon/pull/16)
- Cerere Colab: `runs/requests/20261206-0332-jerry-winner-real-games.md`
- Rulare: neîncepută; așteaptă ca cererea să ajungă pe `main`.

## Verificare pentru joc Java vizibil — 2026-12-06 04:02 EET

- Nu am pornit jocul. În acest mediu nu există proces Java; portul 8080 este ocupat de un proces Python din alt proiect.
- Nu am control de interfață grafică pentru fereastra Java. Pot rula clientul botului prin HTTP și urmări logurile dacă serverul este accesibil din acest mediu.
- Pentru o partidă locală de 500 de tick-uri, serverul Java trebuie pornit pe un endpoint accesibil. Scriptul local existent creează o partidă nouă de 20 de echipe și pornește procesele bot; nu l-am lansat peste serviciul existent.
- Commitul KaiLess `7070497` schimbă licitația live Winner. Evaluatorul de pe `main` încă are variante `second_open` care nu afectează noua cale live; rezultatele acelei ablații nu trebuie interpretate ca test al noii licitații.
