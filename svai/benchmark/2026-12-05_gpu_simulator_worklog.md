# GPU simulator worklog — 2026-12-05

## Obiectiv

Să mutăm simularea de antrenare pe un mediu PyTorch vectorizat, astfel încât zeci/sute de jocuri
independente să ruleze în batch pe CUDA. Jocul Python existent rămâne referința autoritativă.
Antrenarea și reglajul strategiilor se fac întâi în simulator; meciurile pe serverul real rămân doar
validare finală limitată după ce trec paritatea și testele pe seeduri held-out.

## Situația verificată

- `train.py` poate pune politica, optimizerul și PPO update pe CUDA, dar `collect_rollout()` apelează
  secvențial `SpiceRushEnv.reset()/step()` și `Engine` cu obiecte/dicționare Python. Simulatorul,
  observațiile și strategiile rule-based sunt încă în principal pe CPU.
- GTX 1050 Ti local este vizibilă în PyTorch, dar doar schimbarea device-ului politicii nu mută
  tranzițiile jocului pe GPU. Pentru accelerare reală trebuie state tensorizat și operații batch,
  fără `.item()`/copieri host-device la fiecare jucător și tick.
- O evaluare CPU de 1.000 jocuri și apoi una redusă de 320 jocuri au fost oprite înainte de a
  scrie fișierele finale; nu se raportează ca runde complete și nu sunt folosite la leaderboard.
- Main (`893383f`) are toate cele 17 strategii catalogate în `rival_styles.STYLES`. Branchul cu
  testul evaluatorului și auditul live a fost sincronizat cu main în `419731b`; acele modificări nu
  sunt încă integrate pe main.
- `docs/GAME_MANUAL.md` nu există în snapshotul verificat. Referința comportamentală disponibilă
  este `align-real-game-simulator` și `bot/training/simulator/engine.py`.

## Ordinea implementării

1. Măsurăm throughput-ul CPU pe hartă/reguli canonice.
2. Scriem kernelul PyTorch pentru cerere, vânzări, alocarea stocului pe zone și rating; comparăm
   fiecare tick cu `Engine.step_tick()`.
3. Adăugăm starea contractelor fixată în tensori: ACTIVE/QUEUED, capacitate, ordinea de activare,
   livrare, expirare și rambursare.
4. Mutăm licitațiile în tensori: ferestre de 10 secunde, cooldown 500 ms, istoric de bid, licitații
   secvențiale/paralele, fallback de cash și cumpărarea magazinului.
5. Vectorizăm observația/acțiunea și legăm `TorchBatchEnv` la collectorul PPO; toate politicile din
   batch fac forward împreună pe GPU.
6. Facem differential testing pe edge cases și mii de seeduri; verificăm exact banii/stocurile/
   proprietarii/contractele/calificarea și toleranță de rating 1e-6.
7. Măsurăm capetele întregi CPU vs CUDA la batch 1/8/32/64, VRAM, jocuri/secundă și episoade/secundă.
   Păstrăm CPU pentru loturi mici dacă transferurile fac CUDA mai lent.
8. Antrenăm liga de 20 de echipe cu minimum 10 oponenți diferiți, seeduri separate și obiectiv
   avere netă maximă; magazinul cumpărat/calificarea rămâne condiție minimă.
9. Abia după paritate și rezultat held-out stabil rulăm câteva jocuri de validare pe serverul real.

## Criteriul pentru GPU

Nu declarăm GPU acceleration doar fiindcă `torch.cuda.is_available()` este adevărat. O acceptăm când
rollout-ul complet (simulare + politici + transferuri + PPO) are throughput mai bun decât CPU și
toate comparațiile cu referința trec. Kernelul folosește `int64` pentru bani/numărări, reguli
explicite de tie-break și RNG per joc. Dimensiunea batchului este limitată pentru cei 4 GB VRAM.

## Rezultat din această etapă

OpenSpec change-ul pentru simulatorul vectorizat este creat în
`openspec/changes/gpu-vectorized-simulator/`. Primul kernel market și tranziția de tick pentru
contracte sunt implementate; testul folosește 32 de stări randomizate pe CPU și CUDA, plus un
fixture exact pentru tie-break-ul între zone. Am adăugat și primul nucleu de contracte fixe:
livrare, expirare a cozii, activare după preț/ID și eliberarea capacității la expirarea contractelor
active. Am adăugat semnare/anulare batch cu limite pe echipă, slot fix și rambursare cu penalizare
integer-floor. Testele diferențiale pentru șase tickuri coadă/capacitate, refunds și acțiuni valide/
respinse trec pe CPU și CUDA. `test_torch_market` are acum 5 teste; împreună cu `test_evaluate` sunt
11 teste, toate trecute.
Codul kernelurilor este în `bot/training/simulator/torch_market.py` și
`bot/training/simulator/torch_contracts.py`; benchmarkul reproductibil este
`python -m bot.training.simulator.bench_torch_market`.

Microbenchmarkul kernelului (50 tickuri măsurate după 10 warmup, i5-7400 / GTX 1050 Ti 4 GB):

| Batch | CPU env-tick/s | CUDA env-tick/s | Observație |
|---:|---:|---:|---|
| 1 | 1,757 | 601 | CUDA pierde la batch mic |
| 8 | 11,427 | 4,753 | CUDA pierde la batch mic |
| 32 | 28,211 | 18,975 | CUDA pierde la batch mic |
| 64 | 36,970 | 37,665 | aproape egal |
| 128 | 40,023 | 76,795 | CUDA ≈1.92× pentru kernel |
| 256 | n/a | 152,680 | CUDA batch throughput |

Aceste cifre măsoară doar o tranziție de piață și nu reprezintă jocuri/secundă sau throughput de
antrenare. Tick lifecycle-ul și semnarea/anularea contractelor sunt verificate pe CPU și CUDA.
Licitațiile, observațiile, oponenții și collectorul PPO nu sunt încă integrate într-un `TorchBatchEnv`.
Nu reluăm antrenamentul până când acele părți sunt conectate și trec testele de paritate.
