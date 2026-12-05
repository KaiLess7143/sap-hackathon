# Run journal

Written by runs/runner/runner.py. One line per event.

20:28 EET | - | session start t4 Tesla T4 15360MB vram, 2 vCPU, 12975MB RAM
20:28 EET | 20261205-2027-patrick-r0-smoke | run start commit=main runtime=t4 timeout=600s
20:28 EET | 20261205-2027-patrick-r0-smoke | cmd 0: nvidia-smi --query-gpu=name,memory.total --format=csv
20:28 EET | 20261205-2027-patrick-r0-smoke | cmd 1: python -c "import torch;print(torch.cuda.is_available())"
20:28 EET | 20261205-2027-patrick-r0-smoke | cmd 2: free -g
20:28 EET | 20261205-2027-patrick-r0-smoke | cmd 3: nproc
20:28 EET | 20261205-2027-patrick-r0-smoke | run end passed in 16s, CU 0.0
20:28 EET | - | session stop (queue empty), 0.4 min, CU spent 0.0
20:29 EET | - | session start t4 Tesla T4 15360MB vram, 2 vCPU, 12975MB RAM
20:29 EET | 20261205-2028-patrick-r1-unit-tests | run start commit=main runtime=t4 timeout=1800s
20:29 EET | 20261205-2028-patrick-r1-unit-tests | cmd 0: python -m unittest -v bot.training.tests.test_datagen bot.training.tests.test_env_v6 bot.training.te
20:32 EET | 20261205-2028-patrick-r1-unit-tests | cmd 0 FAILED rc=1 after 206.5s
20:32 EET | 20261205-2028-patrick-r1-unit-tests | run end failed in 216s, CU 0.05
20:32 EET | - | session stop (queue empty), 3.8 min, CU spent 0.05
20:37 EET | 20261205-2150-patrick-r2-bench-a100 | failed before run: RuntimeError: colab new failed: le. Install a recommended 3rd party backend package; or, install the keyrings.alt package if you want to use the non-recommended backends. See https://pypi.org/project/keyring for details.). You will be asked to sign in again on the next command. Unlock or configure your keyring, or use --auth=adc.

20:43 EET | - | session stop (probe failed), 4.1 min, CU spent 0.1
20:43 EET | 20261205-2150-patrick-r2-bench-l4 | failed before run: KeyError: 'hw'
20:43 EET | 20261205-2150-patrick-r2-bench-t4 | unavailable before run: Unavailable: colab new failed: [colab] Allocation refused (precondition failed). This can mean too many active sessions, or a temporary usage or capacity limit for the requested runtime. Run `colab stop` to free up a session, wait and retry, or try a different accelerator.
20:43 EET | - | session start t4 Tesla T4 15360MB vram, 2 vCPU, 12975MB RAM
20:43 EET | 20261205-2027-patrick-journal-smoke | run start commit=920f25340cc88c12d1bbc5472538bcec0892ded5 runtime=t4 timeout=1800s
20:44 EET | 20261205-2027-patrick-journal-smoke | cmd 0: pip install -q "matplotlib>=3.7"
20:44 EET | 20261205-2027-patrick-journal-smoke | cmd 1: python -m unittest bot.training.tests.test_game_records -v
20:44 EET | 20261205-2027-patrick-journal-smoke | cmd 2: python -m bot.training.tournament.run --participants rule:champion,rule:strong,rule:adaptive,rule:mu
20:44 EET | 20261205-2027-patrick-journal-smoke | cmd 3: python -m runs.journal.render --games games/20261205-2027-patrick-journal-smoke --out runs/journal/b
20:44 EET | 20261205-2027-patrick-journal-smoke | cmd 4: du -sh games/20261205-2027-patrick-journal-smoke
20:44 EET | 20261205-2027-patrick-journal-smoke | cmd 5: ls -l games/20261205-2027-patrick-journal-smoke | head -5
20:44 EET | 20261205-2027-patrick-journal-smoke | failed before run: TypeError: TarFile.extractall() got an unexpected keyword argument 'filter'
20:44 EET | - | session stop (runtime change), 0.6 min, CU spent 0.0
20:48 EET | 20261205-2150-patrick-r2-bench-l4 | unavailable before run: Unavailable: allocation of L4 timed out after 180s (503/no capacity?)
20:48 EET | - | session start t4 Tesla T4 15360MB vram, 2 vCPU, 12975MB RAM
20:48 EET | 20261205-2150-patrick-r2-bench-t4 | run start commit=main runtime=t4 timeout=1200s
20:48 EET | 20261205-2150-patrick-r2-bench-t4 | cmd 0: python -m bot.training.bench_compute --out runs/results/r2-bench-t4.json
20:49 EET | 20261205-2150-patrick-r2-bench-t4 | run end passed in 42s, CU 0.0
20:49 EET | 20261205-2027-patrick-journal-smoke | run start commit=920f25340cc88c12d1bbc5472538bcec0892ded5 runtime=t4 timeout=1800s
20:49 EET | 20261205-2027-patrick-journal-smoke | cmd 0: pip install -q "matplotlib>=3.7"
20:49 EET | 20261205-2027-patrick-journal-smoke | cmd 1: python -m unittest bot.training.tests.test_game_records -v
20:49 EET | 20261205-2027-patrick-journal-smoke | cmd 2: python -m bot.training.tournament.run --participants rule:champion,rule:strong,rule:adaptive,rule:mu
20:49 EET | 20261205-2027-patrick-journal-smoke | cmd 3: python -m runs.journal.render --games games/20261205-2027-patrick-journal-smoke --out runs/journal/b
20:49 EET | 20261205-2027-patrick-journal-smoke | cmd 4: du -sh games/20261205-2027-patrick-journal-smoke
20:49 EET | 20261205-2027-patrick-journal-smoke | cmd 5: ls -l games/20261205-2027-patrick-journal-smoke | head -5

## Batch 1 (games 1-20)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:champion | 60 | 132,050 | 126,658 | 2.7 | 20 | 60 |
| rule:multi_supplier | 76 | 66,427 | 65,634 | 5.0 | 0 | 76 |
| rule:supplier_hoarder | 16 | 20,012 | 20,450 | 7.9 | 0 | 16 |
| rule:adaptive | 76 | 7,074 | 1,866 | 13.3 | 0 | 76 |
| rule:strong | 76 | 6,135 | 2,769 | 14.7 | 0 | 76 |
| rule:conservative_investor | 16 | 3,954 | 2,060 | 13.9 | 0 | 16 |
| rule:dynamic_economist | 16 | 3,518 | 2,819 | 13.9 | 0 | 16 |
| rule:price_cutter | 16 | 2,157 | 84 | 16.8 | 0 | 16 |
| rule:zone_portfolio | 16 | 1,806 | 1,152 | 13.5 | 0 | 16 |
| rule:fast_adaptive | 16 | 1,306 | 846 | 14.8 | 0 | 16 |
| rule:high_bidder | 16 | 667 | 43 | 17.9 | 0 | 16 |

![net worth per bot](journal/batch-001/boxplot.png)

![net worth over ticks](journal/batch-001/networth.png)

### Map (seed 11, mixed)

![store owners](journal/batch-001/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:champion | 1.4 | 366 | 1.6 | 19,183 | 0.87 | 20,467 | 2.10 | Sandfire Spice Company 48%, Mirage Caravan 47%, Lantern Carriers 5% | 42.4 | 17% | 4.0 |
| rule:multi_supplier | 1.0 | 360 | 9.1 | 47,154 | 0.17 | 55,151 | 2.06 | Sandfire Spice Company 37%, Mirage Caravan 33%, Lantern Carriers 30% | 36.4 | 0% | 4.0 |
| rule:supplier_hoarder | 1.8 | 339 | 15.4 | 40,128 | 0.23 | 42,077 | 2.06 | Sandfire Spice Company 71%, Mirage Caravan 29% | 22.8 | 0% | 4.0 |
| rule:adaptive | 1.0 | 363 | 10.6 | 49,682 | 0.16 | 58,129 | 2.06 | Sandfire Spice Company 100% | 10.0 | 0% | 4.0 |
| rule:strong | 1.3 | 365 | 12.6 | 41,574 | 0.17 | 47,061 | 2.06 | Sandfire Spice Company 80%, Mirage Caravan 20% | 11.5 | 0% | 4.0 |
| rule:conservative_investor | 1.1 | 364 | 14.7 | 37,582 | 0.08 | 41,075 | 1.79 | Sandfire Spice Company 100% | 13.8 | 0% | 4.0 |
| rule:dynamic_economist | 1.8 | 357 | 33.3 | 45,343 | 0.09 | 38,108 | 1.79 | Sandfire Spice Company 100% | 17.6 | 0% | 4.0 |
| rule:price_cutter | 1.2 | 360 | 12.6 | 40,414 | 0.14 | 48,457 | 1.33 | Sandfire Spice Company 85%, Mirage Caravan 15% | 10.1 | 0% | 4.0 |
| rule:zone_portfolio | 1.1 | 382 | 18.0 | 52,110 | 0.11 | 50,870 | 1.79 | Sandfire Spice Company 100% | 13.8 | 0% | 4.0 |
| rule:fast_adaptive | 1.2 | 333 | 29.9 | 24,216 | 0.13 | 58,598 | 1.79 | Sandfire Spice Company 100% | 11.2 | 0% | 4.0 |
| rule:high_bidder | 1.1 | 328 | 22.4 | 51,982 | 0.10 | 58,245 | 2.06 | Sandfire Spice Company 97%, Mirage Caravan 3% | 5.2 | 0% | 4.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:champion leads with mean net worth 132,050 and 20 wins in 60 seats, 99% above rule:multi_supplier.
rule:high_bidder is last (mean 667, mean rank 17.9); 0 bots had seats that ended with no store.

20:49 EET | 20261205-2027-patrick-journal-smoke | journal batch 001 (games 1-20)
20:49 EET | 20261205-2027-patrick-journal-smoke | run end passed in 22s, CU 0.0
20:49 EET | 20261205-2033-patrick-journal-fix | run start commit=56bced11f9be82cc76822a0b892ff8d57412ec02 runtime=t4 timeout=1800s
20:49 EET | 20261205-2033-patrick-journal-fix | cmd 0: pip install -q "matplotlib>=3.7"
20:49 EET | 20261205-2033-patrick-journal-fix | cmd 1: python -m unittest bot.training.tests.test_tournament bot.training.tests.test_game_records -v
20:50 EET | 20261205-2033-patrick-journal-fix | run end passed in 68s, CU 0.0
20:51 EET | - | session stop (runtime change), 2.5 min, CU spent 0.0
20:51 EET | - | session start a100 NVIDIA A100-SXM4-40GB 40960MB vram, 12 vCPU, 85477MB RAM
20:51 EET | 20261205-2105-patrick-r2b-bench-a100 | run start commit=main runtime=a100 timeout=1200s
20:52 EET | 20261205-2105-patrick-r2b-bench-a100 | cmd 0: python -m bot.training.bench_compute --out runs/results/r2b-bench-a100.json
20:55 EET | 20261205-2105-patrick-r2b-bench-a100 | run end passed in 211s, CU 0.0
20:55 EET | - | session stop (exit), 3.7 min, CU spent 0.06
20:55 EET | - | [spicerush-runner-1] max sessions = 2 (colab new failed: [colab] Allocation refused (precondition failed). This can mean too many active sessions, or a temporary usage or capacity limit for the requested runtime. Run `colab stop` to free up a session, wait and retry, or try a different accelerator.)
20:55 EET | - | [spicerush-runner-0] session start t4 Tesla T4 15360MB vram, 2 vCPU, 12975MB RAM
20:55 EET | 20261205-2105-patrick-r2b-bench-t4 | [spicerush-runner-0] run start commit=main runtime=t4 timeout=1200s
20:55 EET | 20261205-2105-patrick-r2b-bench-t4 | [spicerush-runner-0] cmd 0: python -m bot.training.bench_compute --out runs/results/r2b-bench-t4.json
20:57 EET | 20261205-2105-patrick-r2b-bench-t4 | [spicerush-runner-0] run end passed in 86s, CU 0.0
20:57 EET | 20261205-2026-kayus-r3-independence | [spicerush-runner-0] run start commit=main runtime=t4 timeout=2700s
20:57 EET | 20261205-2026-kayus-r3-independence | [spicerush-runner-0] cmd 0: python -m bot.training.strategy_independence --seeds 0:20 --workers $(nproc)
21:00 EET | 20261205-2026-kayus-r3-independence | [spicerush-runner-0] still running (3 min)
21:02 EET | 20261205-2026-kayus-r3-independence | [spicerush-runner-0] run end passed in 289s, CU 0.11
21:02 EET | 20261205-2026-kayus-r4-champion-check | [spicerush-runner-0] run start commit=main runtime=t4 timeout=2700s
21:02 EET | 20261205-2026-kayus-r4-champion-check | [spicerush-runner-0] cmd 0: python openspec/changes/catalog-strategies/champion_check.py --jobs $(nproc)
21:05 EET | 20261205-2026-kayus-r4-champion-check | [spicerush-runner-0] still running (3 min)
21:07 EET | 20261205-2026-kayus-r4-champion-check | [spicerush-runner-0] run end passed in 307s, CU 0.11
21:07 EET | 20261205-2110-patrick-experts-bot | [spicerush-runner-0] run start commit=b50aed6 runtime=t4 timeout=1800s
21:07 EET | 20261205-2110-patrick-experts-bot | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_v6_expert_bot bot.training.tests.test_tournament bot.trai
21:08 EET | 20261205-2110-patrick-experts-bot | [spicerush-runner-0] cmd 0 FAILED rc=1 after 57.4s
21:08 EET | 20261205-2110-patrick-experts-bot | [spicerush-runner-0] run end failed in 64s, CU 0.0
21:08 EET | 20261205-2125-patrick-live-v6 | [spicerush-runner-0] run start commit=b50aed6 runtime=t4 timeout=1800s
21:08 EET | 20261205-2125-patrick-live-v6 | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_live_v6 bot.training.tests.test_live -v
21:08 EET | 20261205-2125-patrick-live-v6 | [spicerush-runner-0] run end passed in 9s, CU 0.0
21:09 EET | 20261205-2150-patrick-moe-league-smoke | [spicerush-runner-0] run start commit=0455ffe runtime=t4 timeout=2700s
21:09 EET | 20261205-2150-patrick-moe-league-smoke | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_v6_expert_bot bot.training.tests.test_tournament bot.trai
21:10 EET | 20261205-2150-patrick-moe-league-smoke | [spicerush-runner-0] still running (2 min)
21:11 EET | 20261205-2150-patrick-moe-league-smoke | [spicerush-runner-0] cmd 0 FAILED rc=1 after 172.3s
21:11 EET | 20261205-2150-patrick-moe-league-smoke | [spicerush-runner-0] run end failed in 179s, CU 0.11
21:12 EET | 20261205-2115-patrick-experts-bot-fix | [spicerush-runner-0] run start commit=3dc9714 runtime=t4 timeout=1800s
21:12 EET | 20261205-2115-patrick-experts-bot-fix | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_v6_expert_bot bot.training.tests.test_tournament bot.trai
21:13 EET | 20261205-2115-patrick-experts-bot-fix | [spicerush-runner-0] run end passed in 71s, CU 0.0
21:13 EET | 20261205-2112-patrick-moe-league-resume | [spicerush-runner-0] run start commit=ffefa4b110e4497b54729b60e9729c21e8b1de02 runtime=t4 timeout=1200s
21:13 EET | 20261205-2112-patrick-moe-league-resume | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_moe_train bot.training.tests.test_moe -v
21:15 EET | 20261205-2112-patrick-moe-league-resume | [spicerush-runner-0] cmd 1: python -m bot.training.moe.train --smoke /content/moe_smoke --workers 2
21:15 EET | 20261205-2112-patrick-moe-league-resume | [spicerush-runner-0] still running (2 min)
21:17 EET | 20261205-2112-patrick-moe-league-resume | [spicerush-runner-0] run end passed in 236s, CU 0.11
21:17 EET | 20261205-2130-patrick-r5-code-tests | [spicerush-runner-0] run start commit=261473e runtime=t4 timeout=1800s
21:17 EET | 20261205-2130-patrick-r5-code-tests | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_experts bot.training.tests.test_experts_ppo bot.training.
21:17 EET | 20261205-2130-patrick-r5-code-tests | [spicerush-runner-0] cmd 0 FAILED rc=1 after 14.5s
21:17 EET | 20261205-2130-patrick-r5-code-tests | [spicerush-runner-0] run end failed in 21s, CU 0.0
21:18 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] run start commit=main runtime=t4 timeout=5400s
21:18 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_param_mlp -v
21:18 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] cmd 1: OMP_NUM_THREADS=1 python -m bot.training.tune_es --bots champion,bargain_hunter,sniper,queue_jumper 
21:21 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] still running (3 min)
21:26 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] still running (8 min)
21:28 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] run end queued in 609s, CU 0.22
21:28 EET | - | [spicerush-runner-0] session stop (exit), 32.6 min, CU spent ~0.66
21:28 EET | - | [spicerush-runner-0] session start t4 Tesla T4 15360MB vram, 2 vCPU, 12975MB RAM
21:28 EET | 20261205-2140-patrick-r5-ppotests | [spicerush-runner-0] run start commit=484ce61 runtime=t4 timeout=1200s
21:28 EET | 20261205-2140-patrick-r5-ppotests | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_experts_ppo -v
21:29 EET | 20261205-2140-patrick-r5-ppotests | [spicerush-runner-0] run end passed in 26s, CU 0.0
21:29 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] run start commit=main runtime=t4 timeout=5400s
21:29 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_param_mlp -v
21:29 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] cmd 1: OMP_NUM_THREADS=1 python -m bot.training.tune_es --bots champion,bargain_hunter,sniper,queue_jumper 
21:33 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] still running (4 min)
21:34 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] run end queued in 277s, CU 0.06
21:34 EET | - | [spicerush-runner-0] session stop (exit), 5.4 min, CU spent ~0.06
21:34 EET | - | [spicerush-runner-0] session start t4 Tesla T4 15360MB vram, 2 vCPU, 12975MB RAM
21:34 EET | 20261205-2141-patrick-r5-datagen-two_store | [spicerush-runner-0] run start commit=484ce61 runtime=t4 timeout=2400s
21:34 EET | 20261205-2141-patrick-r5-datagen-two_store | [spicerush-runner-0] cmd 0: python -m bot.training.experts.r5 datagen --experts two_store --games 200 --workers 2
21:34 EET | 20261205-2141-patrick-r5-datagen-two_store | [spicerush-runner-0] cmd 0 FAILED rc=1 after 1.0s
21:34 EET | 20261205-2141-patrick-r5-datagen-two_store | [spicerush-runner-0] run end failed in 11s, CU 0.0
21:34 EET | 20261205-2142-patrick-r5-datagen-bargain_hunter | [spicerush-runner-0] run start commit=484ce61 runtime=t4 timeout=2400s
21:34 EET | 20261205-2142-patrick-r5-datagen-bargain_hunter | [spicerush-runner-0] cmd 0: python -m bot.training.experts.r5 datagen --experts bargain_hunter --games 200 --workers 2
21:34 EET | 20261205-2142-patrick-r5-datagen-bargain_hunter | [spicerush-runner-0] cmd 0 FAILED rc=1 after 0.6s
21:35 EET | 20261205-2142-patrick-r5-datagen-bargain_hunter | [spicerush-runner-0] run end failed in 7s, CU 0.0
21:35 EET | 20261205-2143-patrick-r5-datagen-queue_jumper | [spicerush-runner-0] run start commit=484ce61 runtime=t4 timeout=2400s
21:35 EET | 20261205-2143-patrick-r5-datagen-queue_jumper | [spicerush-runner-0] cmd 0: python -m bot.training.experts.r5 datagen --experts queue_jumper --games 200 --workers 2
21:35 EET | 20261205-2143-patrick-r5-datagen-queue_jumper | [spicerush-runner-0] cmd 0 FAILED rc=1 after 0.7s
21:35 EET | 20261205-2143-patrick-r5-datagen-queue_jumper | [spicerush-runner-0] run end failed in 13s, CU 0.0
21:35 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] run start commit=main runtime=t4 timeout=5400s
21:35 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_param_mlp -v
21:35 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] cmd 1: OMP_NUM_THREADS=1 python -m bot.training.tune_es --bots champion,bargain_hunter,sniper,queue_jumper 
21:39 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] still running (4 min)
21:44 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] still running (9 min)
21:49 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] still running (14 min)
21:50 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] run end queued in 898s, CU 0.27
21:50 EET | - | [spicerush-runner-0] session stop (exit), 16.4 min, CU spent ~0.27
21:51 EET | - | [spicerush-runner-0] session start t4 Tesla T4 15360MB vram, 2 vCPU, 12975MB RAM
21:51 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] run start commit=main runtime=t4 timeout=5400s
21:51 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_param_mlp -v
21:51 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] cmd 1: OMP_NUM_THREADS=1 python -m bot.training.tune_es --bots champion,bargain_hunter,sniper,queue_jumper 
21:55 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] still running (5 min)
22:03 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] still running (13 min)
22:06 EET | 20261205-2029-kayus-tune-round1 | [spicerush-runner-0] run end queued in 939s, CU 0.33
22:06 EET | - | [spicerush-runner-0] session stop (exit), 15.8 min, CU spent ~0.33
22:07 EET | - | [spicerush-runner-0] session start t4 Tesla T4 15360MB vram, 2 vCPU, 12975MB RAM
22:07 EET | 20261205-2200-patrick-r5-datagen-two_store | [spicerush-runner-0] run start commit=73ed522 runtime=t4 timeout=2400s
