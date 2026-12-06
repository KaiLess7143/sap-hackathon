# CUDA pe câmp calibrat din jocuri reale — 2026-12-06 02:22 EET

## De ce CUDA a fost mai lentă

Benchmarkul anterior a rulat 20 de echipe per joc, dar numai patru jocuri în batch. La fiecare din cele 500 de tick-uri, PyTorch lansează multe operații mici pentru acțiuni și tranziții. Volumul de calcul pentru o stare cu 20 de echipe este prea mic ca să amortizeze costul lansărilor și sincronizărilor. Acțiunile StrongBot sunt reguli Python simple, iar GPU-ul nu accelerează acea logică. De aceea benchmarkul complet a măsurat 3,176 s CUDA față de 0,858 s CPU, deși un test izolat cu 128 de jocuri a arătat aproximativ 16% avantaj CUDA doar pentru tranzițiile economice.

Pentru a obține un câștig real trebuie să mărim batchul de jocuri cu aceeași topologie de hartă și să reducem numărul de kernel-uri mici, eventual prin compilarea/fuzionarea tranziției. CUDA este potrivită pentru inferența politicilor și actualizarea RL atunci când există suficient batch; motorul de licitații secvențial și regulile mici rămân CPU-bound.

## Schimbare implementată

- `bot/training/simulator/cuda_real_field.py` construiește loturi de 20 de echipe pe hărțile din `real_maps.json`, cu piața calibrată din `calibrated.py`, adversarii Climber/QueueJumper și licitația în pași de 250 ms. Candidatul de licitație este `winner`.
- Runnerul oprește jocurile după licitație și pasează copiile identice către comparația CPU/CUDA din `cuda_tensor_full_game.py`; rulează și un baseline CPU multiprocessing cu aceleași seeduri și compară leaderboardurile per echipă.
- Jocul PLAYING folosește profilurile StrongBot fixe ca înainte. Rezultatul validează starea inițială realistă și paritatea economică, dar **nu** pretinde să modeleze comportamentul real al adversarilor în faza PLAYING.
- Batchul folosește o singură topologie de hartă; seedurile sunt eșantionate cu pas egal numărului de hărți, ca fiecare joc din lot să păstreze harta aleasă.
- Cerința și pașii sunt în `openspec/changes/cuda-real-field-rollouts/`.

## Execuție și stare

Nu am rulat teste sau jocuri pe laptop. Protocolul din `openspec/RUNS.md` cere execuție prin runner GPU Colab. Benchmarkul încă trebuie verificat acolo pentru paritate și viteză; nu există încă rezultate noi și nu am pornit antrenare.

Comandă pentru cererea GPU după integrarea branchului:

```bash
python -m bot.training.simulator.cuda_real_field --games 32 --ticks 500 --map-index 0 --cpu-workers 2 --json runs/results/cuda-real-field/map0.json
```

Se rulează separat pentru `--map-index 1`. Pentru o comparație de viteză credibilă, rezultatele trebuie confruntate cu CPU multiprocessing pe exact aceleași seeduri, hartă, roster și politici; benchmarkul actual CPU/CUDA este în proces și nu este încă un comparison against multiprocessing.
