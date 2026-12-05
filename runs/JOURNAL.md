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
22:07 EET | 20261205-2200-patrick-r5-datagen-two_store | [spicerush-runner-0] cmd 0: python -m bot.training.experts.r5 datagen --experts two_store --games 200 --workers 2

## Batch 2 (games 21-40)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:sniper | 23 | 151,095 | 150,689 | 1.9 | 11 | 23 |
| rule:monopoly_hunter | 12 | 133,845 | 133,776 | 4.8 | 1 | 12 |
| rule:champion | 13 | 133,078 | 125,833 | 4.9 | 1 | 13 |
| rule:secure_first | 15 | 132,803 | 134,398 | 4.9 | 2 | 15 |
| rule:queue_jumper | 18 | 129,843 | 128,070 | 4.5 | 1 | 18 |
| rule:cash_fortress | 15 | 124,796 | 124,447 | 5.5 | 0 | 15 |
| rule:dnq_guard | 17 | 120,324 | 117,084 | 6.9 | 0 | 17 |
| rule:value_aggr | 16 | 117,884 | 116,848 | 8.1 | 0 | 16 |
| rule:margin_shield | 10 | 116,693 | 115,591 | 8.2 | 0 | 10 |
| rule:adaptive_snipe | 17 | 115,818 | 114,589 | 8.2 | 0 | 17 |
| rule:rival_reader | 17 | 115,330 | 114,538 | 8.1 | 0 | 17 |
| rule:adaptive_inc | 18 | 113,512 | 113,025 | 9.2 | 1 | 18 |
| rule:value | 13 | 111,837 | 116,263 | 13.2 | 0 | 7 |
| rule:lean_jit | 17 | 104,614 | 104,505 | 11.8 | 0 | 17 |
| rule:bargain_hunter | 10 | 103,409 | 100,000 | 17.9 | 0 | 2 |
| rule:bigzone_fighter | 13 | 102,677 | 103,726 | 9.4 | 1 | 13 |
| rule:two_store | 40 | 83,360 | 81,272 | 11.0 | 2 | 40 |
| rule:multi_supplier | 11 | 46,053 | 47,130 | 13.4 | 0 | 11 |
| rule:supplier_hoarder | 15 | 26,125 | 29,003 | 15.4 | 0 | 15 |
| rule:high_bidder | 13 | 17,524 | 19,738 | 16.1 | 0 | 13 |
| rule:strong | 17 | 15,223 | 16,047 | 16.6 | 0 | 17 |
| rule:sloppy | 8 | 12,414 | 14,488 | 17.0 | 0 | 8 |
| rule:price_cutter | 6 | 11,125 | 13,630 | 16.3 | 0 | 6 |
| rule:adaptive | 17 | 9,014 | 5,800 | 17.5 | 0 | 17 |
| rule:dynamic_economist | 14 | 7,107 | 6,570 | 17.8 | 0 | 14 |
| rule:conservative_investor | 15 | 4,694 | 4,073 | 17.9 | 0 | 15 |

![net worth per bot](journal/batch-002/boxplot.png)

![net worth over ticks](journal/batch-002/networth.png)

### Map (seed 20014, datagen:two_store)

![store owners](journal/batch-002/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:sniper | 1.9 | 352 | 4.3 | 25,350 | 0.49 | 26,015 | 2.06 | Mirage Caravan 36%, Sandfire Spice Company 31%, Lantern Carriers 30% | 73.9 | 94% | 4.9 |
| rule:monopoly_hunter | 1.6 | 350 | 3.9 | 27,383 | 0.40 | 26,492 | 2.32 | Mirage Caravan 41%, Sandfire Spice Company 34%, Lantern Carriers 24% | 56.3 | 93% | 4.9 |
| rule:champion | 1.1 | 358 | 2.1 | 24,935 | 0.52 | 31,397 | 2.07 | Mirage Caravan 39%, Sandfire Spice Company 35%, Lantern Carriers 24% | 41.2 | 94% | 4.9 |
| rule:secure_first | 1.3 | 355 | 29.3 | 16,548 | 0.09 | 34,095 | 2.07 | Mirage Caravan 37%, Lantern Carriers 31%, Sandfire Spice Company 30% | 46.3 | 94% | 4.9 |
| rule:queue_jumper | 1.1 | 377 | 2.7 | 27,854 | 0.39 | 28,107 | 2.12 | Sandfire Spice Company 75%, Mirage Caravan 24%, Lantern Carriers 1% | 44.8 | 94% | 4.9 |
| rule:cash_fortress | 1.0 | 352 | 1.9 | 26,472 | 0.54 | 28,331 | 2.07 | Mirage Caravan 39%, Sandfire Spice Company 35%, Lantern Carriers 25% | 38.1 | 94% | 4.9 |
| rule:dnq_guard | 1.0 | 374 | 2.6 | 22,514 | 0.40 | 28,051 | 2.08 | Mirage Caravan 37%, Sandfire Spice Company 33%, Lantern Carriers 29% | 37.2 | 93% | 4.9 |
| rule:value_aggr | 2.0 | 362 | 15.2 | 23,619 | 0.34 | 36,923 | 1.91 | Mirage Caravan 37%, Lantern Carriers 32%, Sandfire Spice Company 30% | 63.6 | 10% | 4.9 |
| rule:margin_shield | 1.0 | 359 | 2.6 | 27,192 | 0.38 | 25,828 | 2.42 | Mirage Caravan 40%, Sandfire Spice Company 38%, Lantern Carriers 21% | 33.4 | 94% | 4.9 |
| rule:adaptive_snipe | 1.0 | 370 | 3.2 | 23,603 | 0.36 | 30,540 | 1.92 | Mirage Caravan 38%, Sandfire Spice Company 33%, Lantern Carriers 28% | 29.5 | 8% | 4.9 |
| rule:rival_reader | 1.1 | 356 | 2.2 | 23,915 | 0.53 | 29,717 | 1.83 | Mirage Caravan 34%, Sandfire Spice Company 33%, Lantern Carriers 31% | 39.4 | 95% | 4.9 |
| rule:adaptive_inc | 1.2 | 369 | 37.2 | 14,984 | 0.09 | 37,608 | 1.91 | Mirage Caravan 38%, Sandfire Spice Company 31%, Lantern Carriers 29% | 36.3 | 11% | 4.9 |
| rule:value | 0.6 | 366 | 32.9 | 15,673 | 0.04 | 22,700 | 1.92 | Mirage Caravan 39%, Sandfire Spice Company 38%, Lantern Carriers 23% | 19.3 | 8% | 5.0 |
| rule:lean_jit | 1.0 | 353 | 2.4 | 25,422 | 0.41 | 29,085 | 2.09 | Lantern Carriers 35%, Mirage Caravan 27%, Sandfire Spice Company 19% | 92.7 | 4% | 3.0 |
| rule:bargain_hunter | 0.2 | 370 | 1.7 | 26,941 | 0.12 | 25,008 | 2.07 | Sandfire Spice Company 42%, Mirage Caravan 35%, Lantern Carriers 23% | 6.7 | 93% | 4.8 |
| rule:bigzone_fighter | 1.5 | 392 | 2.4 | 39,994 | 0.80 | 46,303 | 1.78 | Lantern Carriers 35%, Sandfire Spice Company 31%, Mirage Caravan 30% | 65.4 | 93% | 4.9 |
| rule:two_store | 1.1 | 350 | 4.4 | 40,746 | 0.29 | 64,388 | 2.10 | Sandfire Spice Company 35%, Mirage Caravan 34%, Lantern Carriers 29% | 35.9 | 27% | 4.9 |
| rule:multi_supplier | 1.0 | 356 | 12.2 | 49,689 | 0.23 | 50,962 | 2.01 | Mirage Caravan 34%, Sandfire Spice Company 33%, Lantern Carriers 33% | 36.0 | 0% | 5.0 |
| rule:supplier_hoarder | 1.5 | 353 | 17.1 | 41,895 | 0.27 | 43,941 | 2.06 | Sandfire Spice Company 76%, Mirage Caravan 24% | 16.1 | 0% | 5.0 |
| rule:high_bidder | 1.0 | 345 | 16.2 | 52,342 | 0.15 | 60,010 | 2.06 | Sandfire Spice Company 100% | 1.2 | 0% | 5.0 |
| rule:strong | 1.5 | 366 | 18.3 | 37,352 | 0.23 | 39,829 | 2.06 | Sandfire Spice Company 100% | 1.3 | 0% | 5.0 |
| rule:sloppy | 1.0 | 375 | 13.5 | 41,442 | 0.18 | 45,010 | 2.06 | Sandfire Spice Company 100% | 2.5 | 0% | 5.0 |
| rule:price_cutter | 1.8 | 348 | 19.0 | 38,682 | 0.35 | 41,113 | 1.28 | Sandfire Spice Company 100% | 0.7 | 0% | 5.0 |
| rule:adaptive | 1.0 | 329 | 11.8 | 44,682 | 0.23 | 48,107 | 2.01 | Sandfire Spice Company 100% | 7.3 | 0% | 5.0 |
| rule:dynamic_economist | 1.1 | 349 | 20.4 | 38,356 | 0.09 | 52,632 | 1.74 | Sandfire Spice Company 100% | 9.3 | 0% | 5.0 |
| rule:conservative_investor | 1.4 | 354 | 14.6 | 34,786 | 0.14 | 39,252 | 1.74 | Sandfire Spice Company 100% | 12.9 | 0% | 5.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:sniper leads with mean net worth 151,095 and 11 wins in 23 seats, 13% above rule:monopoly_hunter.
rule:conservative_investor is last (mean 4,694, mean rank 17.9); 2 bots had seats that ended with no store.

22:09 EET | 20261205-2200-patrick-r5-datagen-two_store | [spicerush-runner-0] journal batch 002 (games 1-20)
22:10 EET | 20261205-2200-patrick-r5-datagen-two_store | [spicerush-runner-0] run end passed in 216s, CU 0.0
22:11 EET | 20261205-2201-patrick-r5-bc-two_store | [spicerush-runner-0] run start commit=7a38ef8 runtime=t4 timeout=1800s
22:11 EET | 20261205-2201-patrick-r5-bc-two_store | [spicerush-runner-0] cmd 0: python -m bot.training.experts.r5 bc --experts two_store --workers 2
22:12 EET | 20261205-2201-patrick-r5-bc-two_store | [spicerush-runner-0] run end passed in 94s, CU 0.09
22:13 EET | 20261205-2201-patrick-r5-datagen-bargain_hunter | [spicerush-runner-0] run start commit=7a38ef8 runtime=t4 timeout=2400s
22:13 EET | 20261205-2201-patrick-r5-datagen-bargain_hunter | [spicerush-runner-0] cmd 0: python -m bot.training.experts.r5 datagen --experts bargain_hunter --games 200 --workers 2
22:14 EET | 20261205-2201-patrick-r5-datagen-bargain_hunter | [spicerush-runner-0] still running (2 min)

## Batch 3 (games 41-60)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:sniper | 10 | 150,899 | 153,196 | 1.9 | 5 | 10 |
| rule:secure_first | 18 | 142,028 | 133,448 | 4.1 | 5 | 18 |
| rule:monopoly_hunter | 13 | 141,115 | 145,163 | 2.8 | 5 | 13 |
| rule:queue_jumper | 11 | 130,875 | 126,313 | 5.5 | 0 | 11 |
| rule:cash_fortress | 21 | 125,817 | 125,807 | 6.9 | 0 | 21 |
| rule:champion | 17 | 122,475 | 121,313 | 6.9 | 0 | 17 |
| rule:value_aggr | 22 | 122,357 | 118,759 | 6.4 | 1 | 22 |
| rule:dnq_guard | 11 | 121,886 | 121,887 | 7.5 | 1 | 11 |
| rule:margin_shield | 13 | 119,818 | 119,401 | 8.1 | 0 | 13 |
| rule:adaptive_snipe | 8 | 119,025 | 117,960 | 8.0 | 0 | 8 |
| rule:rival_reader | 19 | 117,304 | 113,131 | 9.1 | 0 | 19 |
| rule:adaptive_inc | 11 | 117,068 | 111,539 | 9.4 | 0 | 11 |
| rule:two_store | 18 | 116,772 | 125,993 | 6.2 | 2 | 18 |
| rule:bargain_hunter | 40 | 116,476 | 117,311 | 10.1 | 0 | 34 |
| rule:value | 14 | 112,251 | 110,089 | 12.6 | 1 | 7 |
| rule:bigzone_fighter | 8 | 107,647 | 106,132 | 9.0 | 0 | 8 |
| rule:lean_jit | 11 | 103,933 | 102,844 | 13.1 | 0 | 11 |
| rule:multi_supplier | 17 | 53,046 | 49,076 | 13.6 | 0 | 17 |
| rule:supplier_hoarder | 17 | 20,070 | 23,163 | 15.9 | 0 | 17 |
| rule:high_bidder | 11 | 19,738 | 19,738 | 17.3 | 0 | 11 |
| rule:adaptive | 12 | 18,590 | 19,048 | 15.1 | 0 | 12 |
| rule:strong | 13 | 12,796 | 14,272 | 16.8 | 0 | 13 |
| rule:sloppy | 14 | 10,426 | 11,029 | 16.7 | 0 | 14 |
| rule:price_cutter | 17 | 9,365 | 9,838 | 17.2 | 0 | 17 |
| rule:conservative_investor | 19 | 5,652 | 4,682 | 16.4 | 0 | 19 |
| rule:dynamic_economist | 15 | 5,473 | 5,690 | 17.5 | 0 | 15 |

![net worth per bot](journal/batch-003/boxplot.png)

![net worth over ticks](journal/batch-003/networth.png)

### Map (seed 21016, datagen:bargain_hunter)

![store owners](journal/batch-003/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:sniper | 1.7 | 357 | 4.5 | 27,055 | 0.42 | 28,124 | 2.04 | Mirage Caravan 41%, Lantern Carriers 29%, Sandfire Spice Company 27% | 64.8 | 95% | 4.9 |
| rule:secure_first | 1.4 | 379 | 24.6 | 18,726 | 0.11 | 34,369 | 2.06 | Mirage Caravan 40%, Sandfire Spice Company 31%, Lantern Carriers 27% | 54.2 | 94% | 4.9 |
| rule:monopoly_hunter | 1.8 | 380 | 3.5 | 30,130 | 0.56 | 33,167 | 2.32 | Mirage Caravan 40%, Sandfire Spice Company 31%, Lantern Carriers 28% | 67.0 | 94% | 4.9 |
| rule:queue_jumper | 1.0 | 352 | 2.2 | 24,768 | 0.50 | 26,185 | 2.11 | Sandfire Spice Company 85%, Mirage Caravan 14%, Lantern Carriers 1% | 43.2 | 95% | 4.9 |
| rule:cash_fortress | 1.0 | 367 | 1.4 | 26,968 | 0.70 | 27,141 | 2.07 | Mirage Caravan 39%, Sandfire Spice Company 35%, Lantern Carriers 24% | 38.3 | 94% | 4.9 |
| rule:champion | 1.0 | 349 | 2.6 | 23,221 | 0.40 | 24,691 | 2.08 | Mirage Caravan 39%, Sandfire Spice Company 35%, Lantern Carriers 25% | 38.4 | 94% | 4.9 |
| rule:value_aggr | 2.0 | 356 | 10.8 | 29,998 | 0.40 | 35,114 | 1.91 | Mirage Caravan 34%, Lantern Carriers 33%, Sandfire Spice Company 30% | 66.2 | 8% | 4.9 |
| rule:dnq_guard | 1.0 | 357 | 3.6 | 26,010 | 0.32 | 29,254 | 2.07 | Mirage Caravan 37%, Sandfire Spice Company 36%, Lantern Carriers 26% | 40.0 | 95% | 4.9 |
| rule:margin_shield | 1.0 | 352 | 1.9 | 28,209 | 0.52 | 28,260 | 2.42 | Mirage Caravan 37%, Sandfire Spice Company 36%, Lantern Carriers 26% | 33.6 | 94% | 4.9 |
| rule:adaptive_snipe | 1.0 | 385 | 2.5 | 31,241 | 0.44 | 34,955 | 1.92 | Sandfire Spice Company 42%, Mirage Caravan 31%, Lantern Carriers 28% | 33.4 | 8% | 4.9 |
| rule:rival_reader | 1.0 | 361 | 2.2 | 24,411 | 0.49 | 31,535 | 1.85 | Mirage Caravan 37%, Lantern Carriers 30%, Sandfire Spice Company 29% | 40.6 | 95% | 4.9 |
| rule:adaptive_inc | 1.3 | 333 | 21.1 | 21,765 | 0.11 | 33,858 | 1.92 | Sandfire Spice Company 37%, Mirage Caravan 35%, Lantern Carriers 26% | 46.9 | 7% | 4.9 |
| rule:two_store | 1.2 | 351 | 2.8 | 31,714 | 0.44 | 40,971 | 2.07 | Sandfire Spice Company 35%, Mirage Caravan 35%, Lantern Carriers 28% | 49.1 | 94% | 4.9 |
| rule:bargain_hunter | 0.8 | 326 | 2.8 | 21,414 | 0.35 | 26,640 | 2.09 | Mirage Caravan 38%, Sandfire Spice Company 36%, Lantern Carriers 25% | 28.1 | 26% | 4.9 |
| rule:value | 0.7 | 369 | 30.2 | 14,116 | 0.06 | 25,536 | 1.91 | Sandfire Spice Company 36%, Mirage Caravan 32%, Lantern Carriers 28% | 23.9 | 10% | 4.9 |
| rule:bigzone_fighter | 1.6 | 406 | 2.8 | 38,531 | 0.68 | 43,300 | 1.73 | Mirage Caravan 36%, Lantern Carriers 30%, Sandfire Spice Company 27% | 67.6 | 95% | 4.9 |
| rule:lean_jit | 1.1 | 384 | 1.8 | 24,815 | 0.60 | 27,957 | 2.09 | Lantern Carriers 35%, Mirage Caravan 25%, Sandfire Spice Company 17% | 99.5 | 4% | 3.0 |
| rule:multi_supplier | 1.0 | 359 | 14.7 | 46,332 | 0.19 | 46,545 | 2.01 | Mirage Caravan 34%, Sandfire Spice Company 33%, Lantern Carriers 33% | 36.0 | 0% | 5.0 |
| rule:supplier_hoarder | 1.4 | 370 | 17.6 | 42,289 | 0.23 | 44,283 | 2.06 | Sandfire Spice Company 78%, Mirage Caravan 22% | 13.0 | 0% | 5.0 |
| rule:high_bidder | 1.0 | 341 | 14.3 | 53,294 | 0.17 | 60,012 | 2.06 | Sandfire Spice Company 100% | 1.0 | 0% | 5.0 |
| rule:adaptive | 1.0 | 360 | 14.4 | 46,779 | 0.18 | 47,780 | 2.01 | Sandfire Spice Company 100% | 10.2 | 0% | 5.0 |
| rule:strong | 1.4 | 353 | 18.2 | 38,563 | 0.22 | 42,730 | 2.06 | Sandfire Spice Company 100% | 1.4 | 0% | 5.0 |
| rule:sloppy | 1.0 | 346 | 11.0 | 41,920 | 0.20 | 48,200 | 2.06 | Sandfire Spice Company 100% | 2.7 | 0% | 5.0 |
| rule:price_cutter | 1.5 | 356 | 17.0 | 38,298 | 0.24 | 42,534 | 1.28 | Sandfire Spice Company 100% | 1.4 | 0% | 5.0 |
| rule:conservative_investor | 1.3 | 363 | 18.4 | 34,090 | 0.11 | 41,716 | 1.74 | Sandfire Spice Company 100% | 13.3 | 0% | 5.0 |
| rule:dynamic_economist | 1.3 | 333 | 21.3 | 38,737 | 0.10 | 46,756 | 1.74 | Sandfire Spice Company 100% | 9.5 | 0% | 5.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:sniper leads with mean net worth 150,899 and 5 wins in 10 seats, 6% above rule:secure_first.
rule:dynamic_economist is last (mean 5,473, mean rank 17.5); 2 bots had seats that ended with no store.

22:15 EET | 20261205-2201-patrick-r5-datagen-bargain_hunter | [spicerush-runner-0] journal batch 003 (games 1-20)
22:16 EET | 20261205-2201-patrick-r5-datagen-bargain_hunter | [spicerush-runner-0] run end passed in 189s, CU 0.0
22:16 EET | 20261205-2202-patrick-r5-bc-two_store-v2 | [spicerush-runner-0] run start commit=49b8f31 runtime=t4 timeout=2700s
22:16 EET | 20261205-2202-patrick-r5-bc-two_store-v2 | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_experts bot.training.tests.test_experts_r5 -v
22:16 EET | 20261205-2202-patrick-r5-bc-two_store-v2 | [spicerush-runner-0] cmd 0 FAILED rc=1 after 12.4s
22:16 EET | 20261205-2202-patrick-r5-bc-two_store-v2 | [spicerush-runner-0] run end failed in 20s, CU 0.0
22:16 EET | 20261205-2202-patrick-r5-datagen-queue_jumper | [spicerush-runner-0] run start commit=7a38ef8 runtime=t4 timeout=2400s
22:16 EET | 20261205-2202-patrick-r5-datagen-queue_jumper | [spicerush-runner-0] cmd 0: python -m bot.training.experts.r5 datagen --experts queue_jumper --games 200 --workers 2

## Batch 4 (games 61-80)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:sniper | 17 | 150,070 | 148,157 | 2.5 | 5 | 17 |
| rule:secure_first | 10 | 142,879 | 141,171 | 4.0 | 3 | 10 |
| rule:champion | 10 | 132,882 | 129,046 | 5.4 | 0 | 10 |
| rule:cash_fortress | 20 | 131,249 | 128,693 | 5.2 | 2 | 20 |
| rule:queue_jumper | 40 | 128,615 | 122,872 | 6.0 | 5 | 40 |
| rule:dnq_guard | 12 | 124,040 | 124,112 | 7.4 | 0 | 12 |
| rule:monopoly_hunter | 22 | 122,782 | 135,364 | 5.9 | 2 | 22 |
| rule:value_aggr | 10 | 122,623 | 122,943 | 6.2 | 0 | 10 |
| rule:bargain_hunter | 10 | 121,742 | 129,133 | 10.7 | 0 | 6 |
| rule:rival_reader | 13 | 120,615 | 119,840 | 9.1 | 0 | 13 |
| rule:adaptive_snipe | 16 | 118,633 | 116,855 | 8.3 | 0 | 16 |
| rule:margin_shield | 19 | 118,622 | 116,804 | 8.2 | 0 | 19 |
| rule:value | 13 | 116,602 | 111,213 | 12.8 | 1 | 7 |
| rule:adaptive_inc | 13 | 114,436 | 113,754 | 10.5 | 0 | 13 |
| rule:bigzone_fighter | 14 | 109,426 | 104,065 | 9.8 | 1 | 14 |
| rule:lean_jit | 9 | 105,009 | 106,340 | 10.4 | 0 | 9 |
| rule:two_store | 15 | 75,766 | 53,375 | 10.9 | 1 | 15 |
| rule:multi_supplier | 15 | 58,531 | 57,306 | 12.7 | 0 | 15 |
| rule:supplier_hoarder | 9 | 23,601 | 19,893 | 14.7 | 0 | 9 |
| rule:adaptive | 13 | 22,881 | 8,788 | 15.8 | 0 | 13 |
| rule:high_bidder | 25 | 19,738 | 19,738 | 16.0 | 0 | 25 |
| rule:strong | 16 | 12,393 | 14,488 | 17.2 | 0 | 16 |
| rule:price_cutter | 19 | 12,127 | 14,488 | 17.3 | 0 | 19 |
| rule:sloppy | 16 | 11,611 | 14,269 | 17.0 | 0 | 16 |
| rule:conservative_investor | 11 | 5,905 | 4,970 | 18.8 | 0 | 11 |
| rule:dynamic_economist | 13 | 4,170 | 4,790 | 18.2 | 0 | 13 |

![net worth per bot](journal/batch-004/boxplot.png)

![net worth over ticks](journal/batch-004/networth.png)

### Map (seed 22011, datagen:queue_jumper)

![store owners](journal/batch-004/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:sniper | 1.8 | 367 | 4.7 | 22,069 | 0.42 | 24,409 | 2.06 | Mirage Caravan 39%, Sandfire Spice Company 33%, Lantern Carriers 28% | 69.9 | 94% | 4.9 |
| rule:secure_first | 1.5 | 364 | 25.9 | 17,521 | 0.11 | 34,264 | 2.07 | Mirage Caravan 36%, Lantern Carriers 33%, Sandfire Spice Company 28% | 58.6 | 94% | 4.9 |
| rule:champion | 1.1 | 350 | 2.9 | 23,193 | 0.38 | 28,450 | 2.04 | Mirage Caravan 42%, Sandfire Spice Company 32%, Lantern Carriers 25% | 43.1 | 94% | 4.9 |
| rule:cash_fortress | 1.0 | 364 | 1.6 | 29,749 | 0.65 | 31,128 | 2.05 | Mirage Caravan 39%, Sandfire Spice Company 33%, Lantern Carriers 27% | 38.8 | 94% | 4.9 |
| rule:queue_jumper | 1.1 | 359 | 4.0 | 24,912 | 0.29 | 27,507 | 2.14 | Sandfire Spice Company 76%, Mirage Caravan 22%, Lantern Carriers 2% | 36.8 | 27% | 4.9 |
| rule:dnq_guard | 1.0 | 356 | 3.2 | 23,767 | 0.35 | 29,473 | 2.05 | Mirage Caravan 39%, Sandfire Spice Company 32%, Lantern Carriers 29% | 37.2 | 94% | 4.9 |
| rule:monopoly_hunter | 1.6 | 341 | 5.0 | 29,220 | 0.34 | 36,587 | 2.31 | Mirage Caravan 41%, Sandfire Spice Company 36%, Lantern Carriers 23% | 60.2 | 94% | 4.9 |
| rule:value_aggr | 2.0 | 362 | 10.2 | 29,033 | 0.49 | 34,032 | 1.91 | Mirage Caravan 34%, Sandfire Spice Company 33%, Lantern Carriers 31% | 67.8 | 6% | 4.9 |
| rule:bargain_hunter | 0.6 | 355 | 1.8 | 22,416 | 0.35 | 35,510 | 2.06 | Mirage Caravan 43%, Sandfire Spice Company 33%, Lantern Carriers 25% | 24.4 | 95% | 5.0 |
| rule:rival_reader | 1.0 | 356 | 2.4 | 26,287 | 0.45 | 31,055 | 1.83 | Mirage Caravan 41%, Sandfire Spice Company 31%, Lantern Carriers 28% | 40.1 | 96% | 4.9 |
| rule:adaptive_snipe | 1.0 | 349 | 3.0 | 23,807 | 0.37 | 29,696 | 1.91 | Sandfire Spice Company 37%, Mirage Caravan 35%, Lantern Carriers 28% | 31.6 | 4% | 4.9 |
| rule:margin_shield | 1.0 | 383 | 2.8 | 24,203 | 0.35 | 27,868 | 2.42 | Mirage Caravan 44%, Sandfire Spice Company 34%, Lantern Carriers 21% | 31.9 | 94% | 4.9 |
| rule:value | 0.7 | 372 | 39.2 | 16,160 | 0.05 | 27,153 | 1.92 | Mirage Caravan 39%, Sandfire Spice Company 38%, Lantern Carriers 23% | 22.2 | 9% | 4.9 |
| rule:adaptive_inc | 1.1 | 353 | 40.2 | 16,250 | 0.07 | 37,680 | 1.92 | Sandfire Spice Company 36%, Mirage Caravan 33%, Lantern Carriers 29% | 36.1 | 5% | 5.0 |
| rule:bigzone_fighter | 1.6 | 412 | 2.2 | 42,859 | 0.81 | 46,520 | 1.73 | Mirage Caravan 39%, Lantern Carriers 31%, Sandfire Spice Company 29% | 65.7 | 95% | 4.9 |
| rule:lean_jit | 1.0 | 360 | 2.8 | 22,001 | 0.38 | 29,910 | 2.10 | Lantern Carriers 39%, Mirage Caravan 28%, Sandfire Spice Company 17% | 91.0 | 2% | 3.0 |
| rule:two_store | 1.1 | 331 | 3.3 | 44,860 | 0.33 | 80,662 | 2.07 | Mirage Caravan 41%, Sandfire Spice Company 29%, Lantern Carriers 29% | 43.7 | 94% | 4.9 |
| rule:multi_supplier | 1.1 | 373 | 15.2 | 46,655 | 0.20 | 47,466 | 2.01 | Mirage Caravan 33%, Sandfire Spice Company 33%, Lantern Carriers 33% | 38.4 | 0% | 5.0 |
| rule:supplier_hoarder | 1.4 | 354 | 21.7 | 43,074 | 0.21 | 41,887 | 2.06 | Sandfire Spice Company 77%, Mirage Caravan 23% | 17.3 | 0% | 5.0 |
| rule:adaptive | 1.0 | 362 | 12.3 | 48,082 | 0.21 | 53,088 | 2.01 | Sandfire Spice Company 100% | 8.8 | 0% | 5.0 |
| rule:high_bidder | 1.0 | 360 | 11.5 | 50,803 | 0.20 | 60,012 | 2.06 | Sandfire Spice Company 100% | 1.0 | 0% | 5.0 |
| rule:strong | 1.6 | 348 | 16.1 | 38,786 | 0.28 | 42,334 | 2.06 | Sandfire Spice Company 100% | 1.1 | 0% | 5.0 |
| rule:price_cutter | 1.5 | 354 | 18.7 | 38,999 | 0.24 | 40,696 | 1.28 | Sandfire Spice Company 96%, Mirage Caravan 4% | 1.3 | 0% | 5.0 |
| rule:sloppy | 1.0 | 353 | 12.5 | 44,560 | 0.19 | 47,799 | 2.06 | Sandfire Spice Company 100% | 2.6 | 0% | 5.0 |
| rule:conservative_investor | 1.4 | 365 | 20.0 | 38,154 | 0.11 | 41,482 | 1.75 | Sandfire Spice Company 100% | 13.3 | 0% | 5.0 |
| rule:dynamic_economist | 1.4 | 341 | 26.2 | 39,333 | 0.08 | 47,233 | 1.74 | Sandfire Spice Company 100% | 10.8 | 0% | 5.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:sniper leads with mean net worth 150,070 and 5 wins in 17 seats, 5% above rule:secure_first.
rule:dynamic_economist is last (mean 4,170, mean rank 18.2); 2 bots had seats that ended with no store.

22:18 EET | 20261205-2202-patrick-r5-datagen-queue_jumper | [spicerush-runner-0] journal batch 004 (games 1-20)
22:20 EET | 20261205-2202-patrick-r5-datagen-queue_jumper | [spicerush-runner-0] run end passed in 219s, CU 0.11
22:20 EET | 20261205-2000-patrick-play-live | [spicerush-runner-0] run start commit=main runtime=t4 timeout=900s
22:23 EET | 20261205-2000-patrick-play-live | [spicerush-runner-0] still running (3 min)
22:28 EET | 20261205-2000-patrick-play-live | [spicerush-runner-0] still running (8 min)
22:40 EET | - | [spicerush-runner-0] session start t4 Tesla T4 15360MB vram, 2 vCPU, 12975MB RAM
22:40 EET | 20261205-2000-patrick-play-live | [spicerush-runner-0] run start commit=main runtime=t4 timeout=900s
22:40 EET | 20261205-2000-patrick-play-live | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_play_live bot.training.tests.test_live bot.training.tests
22:40 EET | 20261205-2000-patrick-play-live | [spicerush-runner-0] cmd 0 FAILED rc=1 after 7.9s
22:40 EET | 20261205-2000-patrick-play-live | [spicerush-runner-0] run end failed in 29s, CU 0.0
22:41 EET | 20261205-2001-patrick-play-live-real | [spicerush-runner-0] run start commit=main runtime=t4 timeout=1800s
22:41 EET | 20261205-2001-patrick-play-live-real | [spicerush-runner-0] cmd 0: REPO=$PWD bash runs/live/real_server_check.sh
22:45 EET | 20261205-2001-patrick-play-live-real | [spicerush-runner-0] still running (4 min)
22:45 EET | 20261205-2001-patrick-play-live-real | [spicerush-runner-0] cmd 0 FAILED rc=22 after 243.2s
22:45 EET | 20261205-2001-patrick-play-live-real | [spicerush-runner-0] run end failed in 250s, CU 0.03
22:45 EET | 20261205-2001-patrick-sim-speed | [spicerush-runner-0] run start commit=main runtime=t4 timeout=1200s
22:45 EET | 20261205-2001-patrick-sim-speed | [spicerush-runner-0] cmd 0: mkdir -p /tmp/sp && python -m bot.training.sim_bench --games 20 --profile 2>&1 | head -60
22:45 EET | 20261205-2001-patrick-sim-speed | [spicerush-runner-0] cmd 1: python -m bot.training.sim_bench --games 20 --out /tmp/sp/cpy.json
22:45 EET | 20261205-2001-patrick-sim-speed | [spicerush-runner-0] cmd 2: bash runs/runner/pypy_bench.sh
22:47 EET | 20261205-2001-patrick-sim-speed | [spicerush-runner-0] collect failed: unsafe tar member '../../tmp/sp/pypy.json'
22:47 EET | 20261205-2001-patrick-sim-speed | [spicerush-runner-0] run end passed in 122s, CU 0.11
22:47 EET | 20261205-2000-patrick-play-live-real2 | [spicerush-runner-0] run start commit=main runtime=t4 timeout=2400s
22:47 EET | 20261205-2000-patrick-play-live-real2 | [spicerush-runner-0] cmd 0: REPO=$PWD bash runs/live/real_server_check.sh
22:50 EET | 20261205-2000-patrick-play-live-real2 | [spicerush-runner-0] still running (3 min)
22:50 EET | 20261205-2000-patrick-play-live-real2 | [spicerush-runner-0] cmd 0 FAILED rc=1 after 192.4s
22:50 EET | 20261205-2000-patrick-play-live-real2 | [spicerush-runner-0] run end failed in 198s, CU 0.0
22:51 EET | 20261205-2002-patrick-play-live-v2 | [spicerush-runner-0] run start commit=main runtime=t4 timeout=900s
22:51 EET | 20261205-2002-patrick-play-live-v2 | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_play_live bot.training.tests.test_live bot.training.tests
22:51 EET | 20261205-2002-patrick-play-live-v2 | [spicerush-runner-0] cmd 0 FAILED rc=1 after 2.9s
22:51 EET | 20261205-2002-patrick-play-live-v2 | [spicerush-runner-0] run end failed in 9s, CU 0.0
22:51 EET | 20261205-2000-patrick-play-live-real3 | [spicerush-runner-0] run start commit=main runtime=t4 timeout=2400s
22:51 EET | 20261205-2000-patrick-play-live-real3 | [spicerush-runner-0] cmd 0: REPO=$PWD bash runs/live/real_server_check.sh
22:54 EET | 20261205-2000-patrick-play-live-real3 | [spicerush-runner-0] cmd 0 FAILED rc=1 after 194.9s
22:54 EET | 20261205-2000-patrick-play-live-real3 | [spicerush-runner-0] run end failed in 200s, CU 0.11
22:55 EET | 20261205-2000-patrick-play-live-v3 | [spicerush-runner-0] run start commit=main runtime=t4 timeout=900s
22:55 EET | 20261205-2000-patrick-play-live-v3 | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_play_live bot.training.tests.test_live bot.training.tests
22:55 EET | 20261205-2000-patrick-play-live-v3 | [spicerush-runner-0] cmd 0 FAILED rc=1 after 2.8s
22:55 EET | 20261205-2000-patrick-play-live-v3 | [spicerush-runner-0] run end failed in 8s, CU 0.0
22:55 EET | 20261205-2002-patrick-sim-speed-check | [spicerush-runner-0] run start commit=main runtime=t4 timeout=900s
22:55 EET | 20261205-2002-patrick-sim-speed-check | [spicerush-runner-0] still running (0 min)
22:55 EET | 20261205-2002-patrick-sim-speed-check | [spicerush-runner-0] cmd 0: git worktree add /tmp/base 7a7f78e
22:55 EET | 20261205-2002-patrick-sim-speed-check | [spicerush-runner-0] cmd 1: cp bot/training/sim_bench.py /tmp/base/bot/training/ && cd /tmp/base && python -m bot.training.sim_b
22:55 EET | 20261205-2002-patrick-sim-speed-check | [spicerush-runner-0] cmd 2: python -m bot.training.sim_bench --games 20
22:55 EET | 20261205-2002-patrick-sim-speed-check | [spicerush-runner-0] cmd 3: python -c "import json,sys,subprocess;from bot.training.sim_bench import run;print('GOLD',json.dumps
22:55 EET | 20261205-2002-patrick-sim-speed-check | [spicerush-runner-0] cmd 4: python -m bot.training.sim_bench --games 20 --profile 2>&1 | head -22
22:55 EET | 20261205-2002-patrick-sim-speed-check | [spicerush-runner-0] run end passed in 31s, CU 0.0
22:56 EET | 20261205-2203-patrick-r5-bc-two_store-v3 | [spicerush-runner-0] run start commit=0616ac8 runtime=t4 timeout=2700s
22:56 EET | 20261205-2203-patrick-r5-bc-two_store-v3 | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_experts bot.training.tests.test_experts_r5 -v
22:56 EET | 20261205-2203-patrick-r5-bc-two_store-v3 | [spicerush-runner-0] cmd 1: python -m bot.training.experts.r5 bc --experts two_store --workers 2 --force

## Batch 5 (games 81-100)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:two_store | 110 | 380,976 | 321,574 | 5.3 | 16 | 110 |
| rule:multi_supplier | 18 | 380,595 | 333,894 | 2.3 | 4 | 18 |
| expert:r5_work/bc/two_store/bc.pt | 110 | 116,237 | 111,441 | 10.1 | 0 | 110 |
| rule:dynamic_economist | 18 | 109,439 | 59,548 | 12.8 | 0 | 18 |
| rule:supplier_hoarder | 18 | 98,198 | 81,914 | 13.2 | 0 | 18 |
| rule:conservative_investor | 18 | 76,370 | 36,138 | 14.4 | 0 | 18 |
| rule:fast_adaptive | 18 | 74,294 | 38,878 | 15.2 | 0 | 18 |
| rule:zone_portfolio | 18 | 74,219 | 46,800 | 14.9 | 0 | 18 |
| rule:adaptive | 18 | 69,342 | 37,984 | 15.4 | 0 | 18 |
| rule:price_cutter | 18 | 62,460 | 228 | 15.7 | 0 | 18 |
| rule:strong | 18 | 47,010 | 29,274 | 16.1 | 0 | 18 |
| rule:high_bidder | 18 | 2,170 | 115 | 19.7 | 0 | 18 |

![net worth per bot](journal/batch-005/boxplot.png)

![net worth over ticks](journal/batch-005/networth.png)

### Map (seed 40009, mixed)

![store owners](journal/batch-005/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:two_store | 1.1 | 362 | 1.1 | 70,435 | 0.98 | 71,933 | 1.98 | Mirage Caravan 44%, Lantern Carriers 36%, Sandfire Spice Company 18% | 48.5 | 45% | 18.8 |
| rule:multi_supplier | 1.2 | 379 | 17.4 | 46,936 | 0.11 | 44,630 | 2.06 | Sandfire Spice Company 37%, Mirage Caravan 33%, Lantern Carriers 30% | 38.5 | 0% | 20.0 |
| expert:r5_work/bc/two_store/bc.pt | 1.2 | 359 | 11.1 | 57,956 | 0.19 | 80,239 | 2.01 | Amber Supply Cooperative 47%, Mirage Caravan 28%, Sandfire Spice Company 13% | 49.2 | 26% | 11.5 |
| rule:dynamic_economist | 1.4 | 369 | 31.7 | 45,365 | 0.08 | 45,689 | 1.79 | Sandfire Spice Company 100% | 15.2 | 0% | 20.0 |
| rule:supplier_hoarder | 1.8 | 352 | 16.2 | 41,620 | 0.24 | 39,037 | 2.06 | Sandfire Spice Company 57%, Mirage Caravan 43% | 20.2 | 0% | 20.0 |
| rule:conservative_investor | 1.1 | 346 | 20.9 | 43,394 | 0.08 | 48,889 | 1.80 | Sandfire Spice Company 100% | 11.6 | 0% | 20.0 |
| rule:fast_adaptive | 1.6 | 347 | 43.4 | 58,126 | 0.10 | 48,639 | 1.79 | Sandfire Spice Company 100% | 16.6 | 0% | 20.0 |
| rule:zone_portfolio | 1.1 | 339 | 37.2 | 62,768 | 0.08 | 57,411 | 1.79 | Sandfire Spice Company 100% | 12.0 | 0% | 20.0 |
| rule:adaptive | 1.1 | 357 | 13.1 | 46,621 | 0.14 | 52,992 | 2.06 | Sandfire Spice Company 93%, Mirage Caravan 7% | 11.1 | 0% | 20.0 |
| rule:price_cutter | 1.2 | 338 | 18.2 | 43,224 | 0.11 | 44,521 | 1.33 | Sandfire Spice Company 74%, Mirage Caravan 26% | 6.2 | 0% | 20.0 |
| rule:strong | 1.3 | 367 | 20.4 | 43,149 | 0.11 | 42,163 | 2.06 | Sandfire Spice Company 72%, Mirage Caravan 28% | 10.1 | 0% | 20.0 |
| rule:high_bidder | 1.1 | 369 | 19.1 | 49,077 | 0.10 | 56,606 | 2.06 | Sandfire Spice Company 100% | 1.6 | 0% | 20.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:two_store leads with mean net worth 380,976 and 16 wins in 110 seats, 0% above rule:multi_supplier.
rule:high_bidder is last (mean 2,170, mean rank 19.7); 0 bots had seats that ended with no store.

22:58 EET | 20261205-2203-patrick-r5-bc-two_store-v3 | [spicerush-runner-0] journal batch 005 (games 1-20)
22:59 EET | 20261205-2203-patrick-r5-bc-two_store-v3 | [spicerush-runner-0] run end passed in 178s, CU 0.11
22:59 EET | 20261205-2003-patrick-sim-speed-final | [spicerush-runner-0] run start commit=main runtime=t4 timeout=900s
22:59 EET | 20261205-2003-patrick-sim-speed-final | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_sim_equivalence bot.training.tests.test_simulator bot.tra
22:59 EET | 20261205-2003-patrick-sim-speed-final | [spicerush-runner-0] cmd 1: python -m bot.training.sim_bench --games 20
22:59 EET | 20261205-2003-patrick-sim-speed-final | [spicerush-runner-0] cmd 2: python -m bot.training.sim_bench --games 20 --profile 2>&1 | head -22
22:59 EET | 20261205-2003-patrick-sim-speed-final | [spicerush-runner-0] run end passed in 26s, CU 0.0
22:59 EET | 20261205-2203-patrick-r5-datagen-value | [spicerush-runner-0] run start commit=7a38ef8 runtime=t4 timeout=2400s
22:59 EET | 20261205-2203-patrick-r5-datagen-value | [spicerush-runner-0] cmd 0: python -m bot.training.experts.r5 datagen --experts value --games 200 --workers 2

## Batch 6 (games 101-120)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:sniper | 18 | 164,628 | 163,952 | 2.2 | 7 | 18 |
| rule:monopoly_hunter | 16 | 142,378 | 147,000 | 3.1 | 4 | 16 |
| rule:queue_jumper | 9 | 141,174 | 132,587 | 4.1 | 1 | 9 |
| rule:secure_first | 12 | 137,715 | 133,136 | 4.6 | 2 | 12 |
| rule:champion | 11 | 136,186 | 128,327 | 5.5 | 0 | 11 |
| rule:dnq_guard | 11 | 131,688 | 124,039 | 5.5 | 2 | 11 |
| rule:cash_fortress | 11 | 127,584 | 124,469 | 6.1 | 1 | 11 |
| rule:value_aggr | 21 | 126,001 | 123,894 | 5.9 | 0 | 21 |
| rule:bargain_hunter | 13 | 123,741 | 124,799 | 7.6 | 0 | 12 |
| rule:adaptive_inc | 13 | 123,683 | 115,068 | 7.1 | 0 | 13 |
| rule:rival_reader | 6 | 121,884 | 117,871 | 7.7 | 0 | 6 |
| rule:adaptive_snipe | 9 | 121,165 | 117,486 | 7.4 | 0 | 9 |
| rule:margin_shield | 15 | 119,838 | 119,768 | 7.7 | 0 | 15 |
| rule:bigzone_fighter | 13 | 111,236 | 110,285 | 8.0 | 1 | 13 |
| rule:lean_jit | 14 | 109,360 | 106,773 | 9.2 | 0 | 14 |
| rule:value | 40 | 104,422 | 100,000 | 17.9 | 0 | 6 |
| rule:two_store | 16 | 83,155 | 58,872 | 9.4 | 2 | 16 |
| rule:multi_supplier | 25 | 61,655 | 55,582 | 10.9 | 0 | 25 |
| rule:supplier_hoarder | 11 | 22,145 | 27,755 | 13.2 | 0 | 11 |
| rule:high_bidder | 14 | 16,584 | 19,738 | 14.4 | 0 | 14 |
| rule:adaptive | 19 | 14,390 | 8,599 | 15.1 | 0 | 19 |
| rule:price_cutter | 20 | 11,965 | 14,100 | 15.2 | 0 | 20 |
| rule:strong | 14 | 10,818 | 11,219 | 15.4 | 0 | 14 |
| rule:sloppy | 19 | 10,720 | 14,488 | 16.0 | 0 | 19 |
| rule:conservative_investor | 13 | 6,097 | 4,246 | 16.6 | 0 | 13 |
| rule:dynamic_economist | 17 | 5,689 | 4,818 | 15.9 | 0 | 17 |

![net worth per bot](journal/batch-006/boxplot.png)

![net worth over ticks](journal/batch-006/networth.png)

### Map (seed 24004, datagen:value)

![store owners](journal/batch-006/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:sniper | 2.0 | 348 | 4.8 | 29,728 | 0.47 | 30,113 | 2.06 | Mirage Caravan 39%, Lantern Carriers 31%, Sandfire Spice Company 30% | 75.4 | 94% | 4.9 |
| rule:monopoly_hunter | 1.9 | 358 | 4.6 | 28,678 | 0.41 | 29,541 | 2.30 | Mirage Caravan 40%, Sandfire Spice Company 35%, Lantern Carriers 25% | 69.2 | 94% | 4.9 |
| rule:queue_jumper | 1.1 | 358 | 1.7 | 27,612 | 0.67 | 29,328 | 2.10 | Sandfire Spice Company 84%, Mirage Caravan 15%, Lantern Carriers 1% | 50.2 | 94% | 4.9 |
| rule:secure_first | 1.3 | 360 | 33.2 | 17,836 | 0.09 | 30,927 | 2.06 | Sandfire Spice Company 37%, Mirage Caravan 34%, Lantern Carriers 27% | 50.2 | 94% | 4.9 |
| rule:champion | 1.1 | 379 | 2.9 | 28,614 | 0.39 | 32,164 | 2.05 | Mirage Caravan 37%, Sandfire Spice Company 34%, Lantern Carriers 29% | 39.5 | 94% | 4.9 |
| rule:dnq_guard | 1.2 | 349 | 3.7 | 29,343 | 0.37 | 28,728 | 2.07 | Mirage Caravan 40%, Sandfire Spice Company 34%, Lantern Carriers 24% | 46.9 | 93% | 4.9 |
| rule:cash_fortress | 1.0 | 384 | 1.3 | 27,419 | 0.79 | 26,666 | 2.05 | Mirage Caravan 40%, Sandfire Spice Company 35%, Lantern Carriers 24% | 39.3 | 94% | 4.9 |
| rule:value_aggr | 2.0 | 351 | 16.4 | 24,901 | 0.29 | 35,935 | 1.92 | Mirage Caravan 35%, Sandfire Spice Company 33%, Lantern Carriers 31% | 65.2 | 5% | 4.9 |
| rule:bargain_hunter | 0.9 | 368 | 2.4 | 26,661 | 0.44 | 25,243 | 2.05 | Mirage Caravan 42%, Sandfire Spice Company 37%, Lantern Carriers 21% | 35.5 | 94% | 4.9 |
| rule:adaptive_inc | 1.3 | 373 | 31.5 | 19,704 | 0.11 | 37,104 | 1.92 | Sandfire Spice Company 38%, Mirage Caravan 35%, Lantern Carriers 26% | 46.2 | 5% | 4.9 |
| rule:rival_reader | 1.2 | 357 | 2.2 | 24,009 | 0.70 | 25,666 | 1.79 | Mirage Caravan 36%, Sandfire Spice Company 33%, Lantern Carriers 31% | 45.2 | 94% | 4.9 |
| rule:adaptive_snipe | 1.1 | 355 | 3.1 | 28,989 | 0.48 | 29,966 | 1.92 | Sandfire Spice Company 40%, Mirage Caravan 38%, Lantern Carriers 22% | 37.3 | 6% | 4.9 |
| rule:margin_shield | 1.1 | 349 | 1.8 | 25,757 | 0.59 | 25,949 | 2.42 | Mirage Caravan 40%, Sandfire Spice Company 37%, Lantern Carriers 22% | 36.7 | 95% | 4.9 |
| rule:bigzone_fighter | 1.5 | 393 | 2.0 | 38,992 | 0.86 | 41,986 | 1.72 | Mirage Caravan 35%, Sandfire Spice Company 34%, Lantern Carriers 30% | 62.7 | 94% | 4.9 |
| rule:lean_jit | 1.2 | 359 | 1.7 | 28,314 | 0.71 | 30,628 | 2.09 | Lantern Carriers 40%, Mirage Caravan 28%, Sandfire Spice Company 17% | 116.6 | 2% | 3.0 |
| rule:value | 0.2 | 361 | 39.1 | 17,741 | 0.02 | 24,691 | 1.94 | Sandfire Spice Company 37%, Mirage Caravan 35%, Lantern Carriers 27% | 8.0 | 2% | 4.9 |
| rule:two_store | 1.1 | 362 | 2.3 | 49,875 | 0.49 | 72,299 | 2.07 | Mirage Caravan 39%, Sandfire Spice Company 35%, Lantern Carriers 25% | 45.4 | 94% | 4.8 |
| rule:multi_supplier | 1.0 | 375 | 12.6 | 50,314 | 0.21 | 54,681 | 2.01 | Sandfire Spice Company 33%, Mirage Caravan 33%, Lantern Carriers 33% | 36.0 | 0% | 5.0 |
| rule:supplier_hoarder | 1.6 | 357 | 20.8 | 38,066 | 0.23 | 39,541 | 2.06 | Sandfire Spice Company 71%, Mirage Caravan 29% | 16.5 | 0% | 5.0 |
| rule:high_bidder | 1.0 | 345 | 14.4 | 52,256 | 0.15 | 60,401 | 2.06 | Sandfire Spice Company 100% | 1.1 | 0% | 5.0 |
| rule:adaptive | 1.0 | 336 | 11.3 | 45,345 | 0.21 | 49,306 | 2.01 | Sandfire Spice Company 100% | 8.7 | 0% | 5.0 |
| rule:price_cutter | 1.4 | 369 | 17.9 | 42,826 | 0.23 | 43,687 | 1.28 | Sandfire Spice Company 100% | 1.3 | 0% | 5.0 |
| rule:strong | 1.6 | 366 | 16.6 | 40,085 | 0.29 | 41,958 | 2.06 | Sandfire Spice Company 100% | 1.0 | 0% | 5.0 |
| rule:sloppy | 1.0 | 359 | 11.9 | 40,389 | 0.18 | 47,851 | 2.06 | Sandfire Spice Company 100% | 2.4 | 0% | 5.0 |
| rule:conservative_investor | 1.2 | 350 | 21.5 | 34,830 | 0.09 | 42,454 | 1.74 | Sandfire Spice Company 100% | 12.2 | 0% | 5.0 |
| rule:dynamic_economist | 1.4 | 342 | 21.6 | 40,934 | 0.10 | 46,784 | 1.74 | Sandfire Spice Company 100% | 10.2 | 0% | 5.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:sniper leads with mean net worth 164,628 and 7 wins in 18 seats, 16% above rule:monopoly_hunter.
rule:dynamic_economist is last (mean 5,689, mean rank 15.9); 2 bots had seats that ended with no store.

23:01 EET | 20261205-2203-patrick-r5-datagen-value | [spicerush-runner-0] journal batch 006 (games 1-20)
23:02 EET | 20261205-2203-patrick-r5-datagen-value | [spicerush-runner-0] run end passed in 171s, CU 0.11
23:02 EET | 20261205-2204-patrick-r5-datagen-bigzone_fighter | [spicerush-runner-0] run start commit=7a38ef8 runtime=t4 timeout=2400s
23:02 EET | 20261205-2204-patrick-r5-datagen-bigzone_fighter | [spicerush-runner-0] cmd 0: python -m bot.training.experts.r5 datagen --experts bigzone_fighter --games 200 --workers 2

## Batch 7 (games 121-140)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:sniper | 17 | 134,326 | 135,555 | 5.5 | 7 | 15 |
| rule:monopoly_hunter | 14 | 130,116 | 142,138 | 4.0 | 5 | 14 |
| rule:dnq_guard | 12 | 129,259 | 127,504 | 5.3 | 0 | 12 |
| rule:secure_first | 14 | 128,775 | 126,485 | 4.4 | 1 | 14 |
| rule:queue_jumper | 18 | 127,593 | 127,158 | 5.3 | 3 | 18 |
| rule:cash_fortress | 18 | 122,834 | 122,809 | 5.9 | 1 | 18 |
| rule:champion | 12 | 121,806 | 120,956 | 5.6 | 2 | 12 |
| rule:bargain_hunter | 15 | 121,121 | 120,522 | 8.9 | 1 | 11 |
| rule:margin_shield | 16 | 119,115 | 115,652 | 8.1 | 0 | 16 |
| rule:rival_reader | 15 | 118,360 | 117,404 | 8.3 | 0 | 15 |
| rule:adaptive_snipe | 13 | 117,988 | 117,509 | 8.0 | 0 | 13 |
| rule:value_aggr | 14 | 117,808 | 116,756 | 6.6 | 0 | 14 |
| rule:adaptive_inc | 7 | 109,042 | 111,439 | 9.4 | 0 | 7 |
| rule:lean_jit | 12 | 108,029 | 104,787 | 10.0 | 0 | 12 |
| rule:value | 15 | 107,594 | 100,000 | 16.0 | 0 | 4 |
| rule:bigzone_fighter | 40 | 103,604 | 103,208 | 9.7 | 0 | 40 |
| rule:two_store | 15 | 73,560 | 59,084 | 12.4 | 0 | 14 |
| rule:multi_supplier | 18 | 46,806 | 45,609 | 12.6 | 0 | 18 |
| rule:supplier_hoarder | 13 | 23,054 | 27,464 | 14.4 | 0 | 13 |
| rule:high_bidder | 14 | 19,063 | 19,738 | 14.9 | 0 | 14 |
| rule:strong | 17 | 15,736 | 16,385 | 16.7 | 0 | 17 |
| rule:adaptive | 12 | 15,208 | 8,388 | 16.8 | 0 | 12 |
| rule:price_cutter | 16 | 11,945 | 13,162 | 16.4 | 0 | 16 |
| rule:sloppy | 18 | 11,415 | 14,353 | 16.1 | 0 | 18 |
| rule:conservative_investor | 14 | 7,444 | 6,002 | 17.4 | 0 | 14 |
| rule:dynamic_economist | 11 | 4,236 | 3,210 | 17.4 | 0 | 11 |

![net worth per bot](journal/batch-007/boxplot.png)

![net worth over ticks](journal/batch-007/networth.png)

### Map (seed 25014, datagen:bigzone_fighter)

![store owners](journal/batch-007/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:sniper | 1.4 | 351 | 4.4 | 26,606 | 0.33 | 27,653 | 2.05 | Mirage Caravan 36%, Lantern Carriers 31%, Sandfire Spice Company 30% | 50.7 | 94% | 4.9 |
| rule:monopoly_hunter | 1.8 | 345 | 4.4 | 31,510 | 0.42 | 31,660 | 2.31 | Mirage Caravan 37%, Sandfire Spice Company 36%, Lantern Carriers 25% | 68.0 | 94% | 4.9 |
| rule:dnq_guard | 1.0 | 375 | 2.8 | 30,536 | 0.44 | 32,797 | 2.07 | Mirage Caravan 39%, Sandfire Spice Company 32%, Lantern Carriers 29% | 37.1 | 95% | 4.9 |
| rule:secure_first | 1.1 | 336 | 45.2 | 14,529 | 0.07 | 33,021 | 2.07 | Mirage Caravan 37%, Sandfire Spice Company 33%, Lantern Carriers 29% | 41.8 | 94% | 4.9 |
| rule:queue_jumper | 1.1 | 361 | 2.7 | 22,621 | 0.40 | 30,188 | 2.12 | Sandfire Spice Company 77%, Mirage Caravan 22%, Lantern Carriers 1% | 47.8 | 95% | 4.9 |
| rule:cash_fortress | 1.0 | 345 | 2.1 | 26,579 | 0.49 | 27,633 | 2.08 | Sandfire Spice Company 37%, Mirage Caravan 35%, Lantern Carriers 26% | 39.1 | 95% | 4.9 |
| rule:champion | 1.2 | 327 | 2.9 | 24,261 | 0.44 | 26,677 | 2.09 | Mirage Caravan 36%, Sandfire Spice Company 34%, Lantern Carriers 27% | 41.8 | 95% | 4.9 |
| rule:bargain_hunter | 0.7 | 366 | 2.1 | 25,048 | 0.39 | 31,125 | 2.08 | Sandfire Spice Company 37%, Mirage Caravan 32%, Lantern Carriers 29% | 28.2 | 95% | 4.9 |
| rule:margin_shield | 1.1 | 351 | 2.6 | 23,269 | 0.41 | 26,511 | 2.43 | Mirage Caravan 39%, Sandfire Spice Company 36%, Lantern Carriers 24% | 35.4 | 94% | 4.9 |
| rule:rival_reader | 1.0 | 372 | 2.7 | 26,756 | 0.43 | 32,144 | 1.84 | Mirage Caravan 37%, Sandfire Spice Company 32%, Lantern Carriers 29% | 37.9 | 94% | 4.9 |
| rule:adaptive_snipe | 1.0 | 364 | 4.0 | 23,116 | 0.28 | 27,867 | 1.92 | Mirage Caravan 38%, Sandfire Spice Company 33%, Lantern Carriers 27% | 33.0 | 9% | 4.9 |
| rule:value_aggr | 2.0 | 326 | 13.6 | 26,544 | 0.35 | 33,967 | 1.91 | Sandfire Spice Company 37%, Mirage Caravan 33%, Lantern Carriers 28% | 61.4 | 9% | 4.9 |
| rule:adaptive_inc | 1.0 | 371 | 54.7 | 13,058 | 0.06 | 38,974 | 1.91 | Sandfire Spice Company 40%, Mirage Caravan 33%, Lantern Carriers 25% | 32.6 | 12% | 5.0 |
| rule:lean_jit | 1.0 | 357 | 2.5 | 22,294 | 0.41 | 22,371 | 2.10 | Lantern Carriers 34%, Mirage Caravan 25%, Sandfire Spice Company 19% | 93.8 | 3% | 3.0 |
| rule:value | 0.3 | 354 | 38.4 | 15,720 | 0.02 | 25,227 | 1.93 | Sandfire Spice Company 39%, Lantern Carriers 30%, Mirage Caravan 28% | 10.6 | 8% | 4.9 |
| rule:bigzone_fighter | 1.6 | 396 | 3.0 | 36,231 | 0.68 | 42,793 | 1.80 | Mirage Caravan 33%, Lantern Carriers 33%, Sandfire Spice Company 31% | 55.8 | 23% | 4.9 |
| rule:two_store | 0.9 | 362 | 3.4 | 37,997 | 0.29 | 75,635 | 2.08 | Sandfire Spice Company 38%, Mirage Caravan 35%, Lantern Carriers 26% | 36.5 | 95% | 4.9 |
| rule:multi_supplier | 1.1 | 353 | 15.9 | 45,805 | 0.18 | 46,854 | 2.01 | Mirage Caravan 34%, Sandfire Spice Company 33%, Lantern Carriers 33% | 37.9 | 0% | 5.0 |
| rule:supplier_hoarder | 1.6 | 334 | 16.5 | 37,316 | 0.28 | 42,511 | 2.06 | Sandfire Spice Company 68%, Mirage Caravan 32% | 16.8 | 0% | 5.0 |
| rule:high_bidder | 1.0 | 340 | 18.9 | 55,799 | 0.15 | 60,012 | 2.06 | Sandfire Spice Company 100% | 1.1 | 0% | 5.0 |
| rule:strong | 1.5 | 357 | 17.8 | 36,750 | 0.26 | 42,873 | 2.06 | Sandfire Spice Company 100% | 1.1 | 0% | 5.0 |
| rule:adaptive | 1.0 | 373 | 10.2 | 47,016 | 0.25 | 53,627 | 2.01 | Sandfire Spice Company 100% | 8.3 | 0% | 5.0 |
| rule:price_cutter | 1.7 | 361 | 22.4 | 41,249 | 0.24 | 38,681 | 1.28 | Sandfire Spice Company 100% | 1.1 | 0% | 5.0 |
| rule:sloppy | 1.0 | 372 | 12.2 | 42,913 | 0.20 | 47,232 | 2.06 | Sandfire Spice Company 100% | 2.4 | 0% | 5.0 |
| rule:conservative_investor | 1.1 | 354 | 21.7 | 31,152 | 0.08 | 45,789 | 1.74 | Sandfire Spice Company 100% | 12.9 | 0% | 5.0 |
| rule:dynamic_economist | 1.3 | 367 | 17.4 | 39,460 | 0.11 | 49,560 | 1.74 | Sandfire Spice Company 100% | 11.5 | 0% | 5.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:sniper leads with mean net worth 134,326 and 7 wins in 17 seats, 3% above rule:monopoly_hunter.
rule:dynamic_economist is last (mean 4,236, mean rank 17.4); 4 bots had seats that ended with no store.

23:04 EET | 20261205-2204-patrick-r5-datagen-bigzone_fighter | [spicerush-runner-0] journal batch 007 (games 1-20)
23:06 EET | 20261205-2204-patrick-r5-datagen-bigzone_fighter | [spicerush-runner-0] run end passed in 198s, CU 0.0
23:06 EET | 20261205-2204-patrick-r5-diagnose-two_store | [spicerush-runner-0] run start commit=ade3dd4 runtime=t4 timeout=2700s
23:06 EET | 20261205-2204-patrick-r5-diagnose-two_store | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_experts bot.training.tests.test_experts_r5 bot.training.t
23:06 EET | 20261205-2204-patrick-r5-diagnose-two_store | [spicerush-runner-0] cmd 1: python -m bot.training.experts.r5 bc --experts two_store --workers 2 --no-playcheck
23:06 EET | 20261205-2204-patrick-r5-diagnose-two_store | [spicerush-runner-0] cmd 2: python -m bot.training.experts.diagnose --expert two_store --ckpt r5_work/bc/two_store/bc.pt --games
23:09 EET | 20261205-2204-patrick-r5-diagnose-two_store | [spicerush-runner-0] still running (4 min)
23:13 EET | 20261205-2204-patrick-r5-diagnose-two_store | [spicerush-runner-0] cmd 3: python -m bot.training.experts.r5 datagen --experts two_store --games 200 --workers 2 --ticks 200 --
23:15 EET | 20261205-2204-patrick-r5-diagnose-two_store | [spicerush-runner-0] still running (9 min)

## Batch 8 (games 141-160)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:bargain_hunter | 10 | 448,292 | 468,276 | 6.8 | 1 | 8 |
| rule:sniper | 23 | 437,762 | 426,431 | 7.3 | 5 | 17 |
| rule:rival_reader | 17 | 419,603 | 324,934 | 5.8 | 1 | 17 |
| rule:dnq_guard | 17 | 409,624 | 453,831 | 7.3 | 2 | 15 |
| rule:adaptive_snipe | 17 | 377,139 | 299,279 | 7.1 | 2 | 16 |
| rule:adaptive_inc | 18 | 371,912 | 319,153 | 6.2 | 2 | 18 |
| rule:bigzone_fighter | 13 | 365,250 | 337,069 | 6.6 | 1 | 13 |
| rule:value | 13 | 357,893 | 305,184 | 7.1 | 1 | 13 |
| rule:monopoly_hunter | 12 | 351,960 | 257,818 | 9.2 | 1 | 12 |
| rule:queue_jumper | 18 | 347,273 | 282,986 | 6.9 | 2 | 18 |
| rule:two_store | 40 | 330,511 | 304,550 | 7.5 | 0 | 40 |
| rule:champion | 13 | 307,017 | 267,336 | 8.4 | 0 | 13 |
| rule:secure_first | 15 | 289,383 | 236,246 | 8.9 | 0 | 15 |
| rule:margin_shield | 10 | 283,387 | 225,110 | 9.3 | 1 | 10 |
| rule:value_aggr | 16 | 276,656 | 238,430 | 10.2 | 1 | 16 |
| rule:cash_fortress | 15 | 217,499 | 278,327 | 11.4 | 0 | 15 |
| rule:lean_jit | 17 | 171,625 | 151,963 | 12.9 | 0 | 17 |
| rule:multi_supplier | 11 | 147,729 | 73,360 | 13.5 | 0 | 11 |
| rule:supplier_hoarder | 15 | 55,134 | 45,273 | 15.4 | 0 | 15 |
| rule:dynamic_economist | 14 | 55,009 | 48,076 | 16.9 | 0 | 14 |
| rule:adaptive | 17 | 52,334 | 30,788 | 16.6 | 0 | 17 |
| rule:sloppy | 8 | 48,475 | 47,398 | 15.0 | 0 | 8 |
| rule:strong | 17 | 37,270 | 34,490 | 17.1 | 0 | 17 |
| rule:price_cutter | 6 | 37,029 | 35,738 | 17.5 | 0 | 6 |
| rule:high_bidder | 13 | 33,643 | 33,738 | 17.9 | 0 | 13 |
| rule:conservative_investor | 15 | 18,208 | 238 | 18.5 | 0 | 15 |

![net worth per bot](journal/batch-008/boxplot.png)

![net worth over ticks](journal/batch-008/networth.png)

### Map (seed 20010, datagen:two_store)

![store owners](journal/batch-008/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:bargain_hunter | 1.2 | 366 | 4.7 | 36,497 | 0.29 | 36,206 | 1.95 | Lantern Carriers 37%, Mirage Caravan 29%, Sandfire Spice Company 28% | 52.1 | 90% | 19.4 |
| rule:sniper | 1.3 | 338 | 9.8 | 40,654 | 0.17 | 19,471 | 1.95 | Lantern Carriers 35%, Mirage Caravan 34%, Sandfire Spice Company 23% | 54.5 | 90% | 19.2 |
| rule:rival_reader | 1.4 | 371 | 4.3 | 32,885 | 0.40 | 38,982 | 1.76 | Mirage Caravan 36%, Lantern Carriers 34%, Sandfire Spice Company 20% | 59.4 | 91% | 19.2 |
| rule:dnq_guard | 1.3 | 365 | 3.8 | 30,528 | 0.39 | 35,087 | 1.95 | Lantern Carriers 36%, Mirage Caravan 32%, Sandfire Spice Company 24% | 50.8 | 90% | 19.3 |
| rule:adaptive_snipe | 1.2 | 341 | 3.8 | 31,389 | 0.38 | 39,206 | 1.82 | Mirage Caravan 36%, Lantern Carriers 30%, Sandfire Spice Company 30% | 54.4 | 1% | 18.8 |
| rule:adaptive_inc | 1.1 | 383 | 26.3 | 25,516 | 0.10 | 67,500 | 1.82 | Mirage Caravan 38%, Lantern Carriers 35%, Sandfire Spice Company 24% | 62.3 | 1% | 18.8 |
| rule:bigzone_fighter | 1.1 | 380 | 2.1 | 47,906 | 0.61 | 69,794 | 1.63 | Lantern Carriers 38%, Mirage Caravan 35%, Sandfire Spice Company 14% | 81.9 | 92% | 18.1 |
| rule:value | 1.2 | 360 | 30.8 | 28,310 | 0.09 | 62,667 | 1.82 | Mirage Caravan 41%, Lantern Carriers 30%, Sandfire Spice Company 23% | 52.1 | 1% | 19.1 |
| rule:monopoly_hunter | 1.2 | 360 | 4.2 | 46,115 | 0.39 | 52,623 | 2.22 | Mirage Caravan 38%, Sandfire Spice Company 33%, Lantern Carriers 28% | 42.2 | 90% | 19.1 |
| rule:queue_jumper | 1.1 | 352 | 3.8 | 45,400 | 0.34 | 62,938 | 2.01 | Sandfire Spice Company 92%, Mirage Caravan 8% | 49.4 | 91% | 19.3 |
| rule:two_store | 1.1 | 356 | 3.3 | 44,851 | 0.39 | 69,626 | 1.97 | Mirage Caravan 40%, Lantern Carriers 30%, Sandfire Spice Company 26% | 49.9 | 45% | 18.7 |
| rule:champion | 1.2 | 355 | 3.5 | 50,706 | 0.37 | 61,407 | 1.96 | Lantern Carriers 37%, Mirage Caravan 33%, Sandfire Spice Company 24% | 41.5 | 90% | 19.2 |
| rule:secure_first | 1.0 | 367 | 1.0 | 85,000 | 1.00 | 85,000 | 1.94 | Mirage Caravan 41%, Lantern Carriers 38%, Sandfire Spice Company 18% | 48.7 | 90% | 18.7 |
| rule:margin_shield | 1.3 | 372 | 5.5 | 43,773 | 0.28 | 54,572 | 2.34 | Mirage Caravan 47%, Lantern Carriers 30%, Sandfire Spice Company 21% | 38.6 | 90% | 19.3 |
| rule:value_aggr | 1.0 | 331 | 23.0 | 19,018 | 0.10 | 75,134 | 1.82 | Mirage Caravan 36%, Lantern Carriers 34%, Sandfire Spice Company 25% | 47.3 | 1% | 18.8 |
| rule:cash_fortress | 1.0 | 361 | 2.7 | 28,540 | 0.47 | 49,509 | 2.17 | Mirage Caravan 38%, Lantern Carriers 34%, Sandfire Spice Company 23% | 31.3 | 91% | 18.7 |
| rule:lean_jit | 1.2 | 370 | 4.2 | 49,886 | 0.33 | 60,943 | 1.96 | Lantern Carriers 39%, Mirage Caravan 24%, Saltglass Supply Cooperative 15% | 453.5 | 0% | 3.0 |
| rule:multi_supplier | 1.2 | 342 | 24.5 | 49,270 | 0.12 | 47,156 | 2.01 | Sandfire Spice Company 35%, Mirage Caravan 34%, Lantern Carriers 31% | 39.0 | 0% | 20.0 |
| rule:supplier_hoarder | 1.8 | 373 | 30.2 | 44,845 | 0.17 | 34,422 | 2.06 | Sandfire Spice Company 92%, Mirage Caravan 8% | 19.8 | 0% | 20.0 |
| rule:dynamic_economist | 1.0 | 354 | 22.2 | 43,815 | 0.08 | 70,658 | 1.77 | Sandfire Spice Company 100% | 8.9 | 0% | 20.0 |
| rule:adaptive | 1.1 | 344 | 19.4 | 46,970 | 0.12 | 48,559 | 2.01 | Sandfire Spice Company 100% | 1.8 | 0% | 20.0 |
| rule:sloppy | 1.0 | 361 | 14.9 | 42,437 | 0.13 | 51,525 | 2.06 | - | 0.0 | 0% | - |
| rule:strong | 1.7 | 361 | 28.3 | 39,079 | 0.16 | 36,773 | 2.06 | - | 0.0 | 0% | - |
| rule:price_cutter | 1.7 | 364 | 24.2 | 43,855 | 0.18 | 37,783 | 1.28 | - | 0.0 | 0% | - |
| rule:high_bidder | 1.1 | 363 | 41.1 | 57,343 | 0.07 | 61,617 | 2.06 | - | 0.0 | 0% | - |
| rule:conservative_investor | 1.1 | 345 | 27.7 | 41,395 | 0.07 | 48,429 | 1.75 | Sandfire Spice Company 100% | 5.0 | 0% | 20.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:bargain_hunter leads with mean net worth 448,292 and 1 wins in 10 seats, 2% above rule:sniper.
rule:conservative_investor is last (mean 18,208, mean rank 18.5); 4 bots had seats that ended with no store.

23:15 EET | 20261205-2204-patrick-r5-diagnose-two_store | [spicerush-runner-0] journal batch 008 (games 1-20)
23:18 EET | 20261205-2204-patrick-r5-diagnose-two_store | [spicerush-runner-0] cmd 4: python -m bot.training.experts.r5 bc --experts two_store --workers 2 --force
23:20 EET | 20261205-2204-patrick-r5-diagnose-two_store | [spicerush-runner-0] cmd 5: python -m bot.training.experts.diagnose --expert two_store --ckpt r5_work/bc/two_store/bc.pt --games

## Batch 9 (games 161-200)

### Leaderboard

| bot | seats | mean net worth | median | mean rank | wins | seats with a store |
|---|---|---|---|---|---|---|
| rule:bargain_hunter | 10 | 448,292 | 468,276 | 6.8 | 1 | 8 |
| rule:sniper | 23 | 437,762 | 426,431 | 7.3 | 5 | 17 |
| rule:rival_reader | 17 | 419,603 | 324,934 | 5.8 | 1 | 17 |
| rule:dnq_guard | 17 | 409,624 | 453,831 | 7.3 | 2 | 15 |
| rule:adaptive_snipe | 17 | 377,139 | 299,279 | 7.1 | 2 | 16 |
| rule:adaptive_inc | 18 | 371,912 | 319,153 | 6.2 | 2 | 18 |
| rule:two_store | 150 | 366,140 | 319,196 | 6.0 | 20 | 150 |
| rule:bigzone_fighter | 13 | 365,250 | 337,069 | 6.6 | 1 | 13 |
| rule:value | 13 | 357,893 | 305,184 | 7.1 | 1 | 13 |
| rule:monopoly_hunter | 12 | 351,960 | 257,818 | 9.2 | 1 | 12 |
| rule:queue_jumper | 18 | 347,273 | 282,986 | 6.9 | 2 | 18 |
| rule:champion | 13 | 307,017 | 267,336 | 8.4 | 0 | 13 |
| rule:secure_first | 15 | 289,383 | 236,246 | 8.9 | 0 | 15 |
| rule:margin_shield | 10 | 283,387 | 225,110 | 9.3 | 1 | 10 |
| rule:value_aggr | 16 | 276,656 | 238,430 | 10.2 | 1 | 16 |
| expert:r5_work/bc/two_store/bc.pt | 110 | 253,464 | 239,340 | 7.8 | 0 | 110 |
| rule:cash_fortress | 15 | 217,499 | 278,327 | 11.4 | 0 | 15 |
| rule:multi_supplier | 29 | 186,398 | 155,579 | 11.7 | 0 | 29 |
| rule:lean_jit | 17 | 171,625 | 151,963 | 12.9 | 0 | 17 |
| rule:dynamic_economist | 32 | 89,598 | 50,480 | 15.1 | 0 | 32 |
| rule:supplier_hoarder | 33 | 88,338 | 63,228 | 14.2 | 0 | 33 |
| rule:adaptive | 35 | 62,769 | 30,788 | 15.9 | 0 | 35 |
| rule:zone_portfolio | 18 | 62,607 | 43,098 | 15.4 | 0 | 18 |
| rule:price_cutter | 24 | 57,000 | 27,840 | 17.0 | 0 | 24 |
| rule:conservative_investor | 33 | 56,547 | 35,090 | 16.8 | 0 | 33 |
| rule:fast_adaptive | 18 | 53,984 | 37,369 | 15.6 | 0 | 18 |
| rule:sloppy | 8 | 48,475 | 47,398 | 15.0 | 0 | 8 |
| rule:strong | 35 | 44,931 | 32,960 | 17.2 | 0 | 35 |
| rule:high_bidder | 31 | 18,468 | 334 | 18.7 | 0 | 31 |

![net worth per bot](journal/batch-009/boxplot.png)

![net worth over ticks](journal/batch-009/networth.png)

### Map (seed 40003, mixed)

![store owners](journal/batch-009/map.png)

### Strategy profile

| bot | stores | store capacity | bids/game | mean bid | auction win rate | mean win price | price / wholesale | supplier mix | contracts/game | cancelled | mean duration |
|---|---|---|---|---|---|---|---|---|---|---|---|
| rule:bargain_hunter | 1.2 | 366 | 4.7 | 36,497 | 0.29 | 36,206 | 1.95 | Lantern Carriers 37%, Mirage Caravan 29%, Sandfire Spice Company 28% | 52.1 | 90% | 19.4 |
| rule:sniper | 1.3 | 338 | 9.8 | 40,654 | 0.17 | 19,471 | 1.95 | Lantern Carriers 35%, Mirage Caravan 34%, Sandfire Spice Company 23% | 54.5 | 90% | 19.2 |
| rule:rival_reader | 1.4 | 371 | 4.3 | 32,885 | 0.40 | 38,982 | 1.76 | Mirage Caravan 36%, Lantern Carriers 34%, Sandfire Spice Company 20% | 59.4 | 91% | 19.2 |
| rule:dnq_guard | 1.3 | 365 | 3.8 | 30,528 | 0.39 | 35,087 | 1.95 | Lantern Carriers 36%, Mirage Caravan 32%, Sandfire Spice Company 24% | 50.8 | 90% | 19.3 |
| rule:adaptive_snipe | 1.2 | 341 | 3.8 | 31,389 | 0.38 | 39,206 | 1.82 | Mirage Caravan 36%, Lantern Carriers 30%, Sandfire Spice Company 30% | 54.4 | 1% | 18.8 |
| rule:adaptive_inc | 1.1 | 383 | 26.3 | 25,516 | 0.10 | 67,500 | 1.82 | Mirage Caravan 38%, Lantern Carriers 35%, Sandfire Spice Company 24% | 62.3 | 1% | 18.8 |
| rule:two_store | 1.1 | 361 | 1.7 | 56,487 | 0.70 | 69,612 | 1.98 | Lantern Carriers 39%, Mirage Caravan 39%, Sandfire Spice Company 19% | 50.3 | 45% | 18.6 |
| rule:bigzone_fighter | 1.1 | 380 | 2.1 | 47,906 | 0.61 | 69,794 | 1.63 | Lantern Carriers 38%, Mirage Caravan 35%, Sandfire Spice Company 14% | 81.9 | 92% | 18.1 |
| rule:value | 1.2 | 360 | 30.8 | 28,310 | 0.09 | 62,667 | 1.82 | Mirage Caravan 41%, Lantern Carriers 30%, Sandfire Spice Company 23% | 52.1 | 1% | 19.1 |
| rule:monopoly_hunter | 1.2 | 360 | 4.2 | 46,115 | 0.39 | 52,623 | 2.22 | Mirage Caravan 38%, Sandfire Spice Company 33%, Lantern Carriers 28% | 42.2 | 90% | 19.1 |
| rule:queue_jumper | 1.1 | 352 | 3.8 | 45,400 | 0.34 | 62,938 | 2.01 | Sandfire Spice Company 92%, Mirage Caravan 8% | 49.4 | 91% | 19.3 |
| rule:champion | 1.2 | 355 | 3.5 | 50,706 | 0.37 | 61,407 | 1.96 | Lantern Carriers 37%, Mirage Caravan 33%, Sandfire Spice Company 24% | 41.5 | 90% | 19.2 |
| rule:secure_first | 1.0 | 367 | 1.0 | 85,000 | 1.00 | 85,000 | 1.94 | Mirage Caravan 41%, Lantern Carriers 38%, Sandfire Spice Company 18% | 48.7 | 90% | 18.7 |
| rule:margin_shield | 1.3 | 372 | 5.5 | 43,773 | 0.28 | 54,572 | 2.34 | Mirage Caravan 47%, Lantern Carriers 30%, Sandfire Spice Company 21% | 38.6 | 90% | 19.3 |
| rule:value_aggr | 1.0 | 331 | 23.0 | 19,018 | 0.10 | 75,134 | 1.82 | Mirage Caravan 36%, Lantern Carriers 34%, Sandfire Spice Company 25% | 47.3 | 1% | 18.8 |
| expert:r5_work/bc/two_store/bc.pt | 1.2 | 358 | 9.9 | 60,352 | 0.22 | 81,374 | 2.01 | Mirage Caravan 47%, Lantern Carriers 37%, Sandfire Spice Company 17% | 69.1 | 29% | 19.2 |
| rule:cash_fortress | 1.0 | 361 | 2.7 | 28,540 | 0.47 | 49,509 | 2.17 | Mirage Caravan 38%, Lantern Carriers 34%, Sandfire Spice Company 23% | 31.3 | 91% | 18.7 |
| rule:multi_supplier | 1.1 | 354 | 20.2 | 46,938 | 0.10 | 48,869 | 2.04 | Sandfire Spice Company 35%, Mirage Caravan 35%, Lantern Carriers 30% | 35.3 | 0% | 20.0 |
| rule:lean_jit | 1.2 | 370 | 4.2 | 49,886 | 0.33 | 60,943 | 1.96 | Lantern Carriers 39%, Mirage Caravan 24%, Saltglass Supply Cooperative 15% | 453.5 | 0% | 3.0 |
| rule:dynamic_economist | 1.4 | 356 | 26.6 | 44,812 | 0.09 | 49,766 | 1.78 | Sandfire Spice Company 100% | 14.5 | 0% | 20.0 |
| rule:supplier_hoarder | 1.6 | 369 | 22.7 | 43,933 | 0.17 | 39,792 | 2.06 | Sandfire Spice Company 82%, Mirage Caravan 18% | 17.7 | 0% | 20.0 |
| rule:adaptive | 1.1 | 345 | 16.6 | 46,572 | 0.14 | 49,790 | 2.04 | Sandfire Spice Company 90%, Mirage Caravan 10% | 7.1 | 0% | 20.0 |
| rule:zone_portfolio | 1.1 | 343 | 34.9 | 63,555 | 0.08 | 60,769 | 1.79 | Sandfire Spice Company 100% | 11.6 | 0% | 20.0 |
| rule:price_cutter | 1.3 | 364 | 20.8 | 44,248 | 0.12 | 43,093 | 1.32 | Sandfire Spice Company 77%, Mirage Caravan 23% | 5.8 | 0% | 20.0 |
| rule:conservative_investor | 1.1 | 350 | 22.8 | 42,231 | 0.08 | 49,418 | 1.78 | Sandfire Spice Company 100% | 8.6 | 0% | 20.0 |
| rule:fast_adaptive | 1.4 | 348 | 44.6 | 57,499 | 0.09 | 52,709 | 1.79 | Sandfire Spice Company 100% | 15.9 | 0% | 20.0 |
| rule:sloppy | 1.0 | 361 | 14.9 | 42,437 | 0.13 | 51,525 | 2.06 | - | 0.0 | 0% | - |
| rule:strong | 1.4 | 366 | 25.4 | 41,467 | 0.12 | 39,619 | 2.06 | Sandfire Spice Company 74%, Mirage Caravan 26% | 3.7 | 0% | 20.0 |
| rule:high_bidder | 1.3 | 359 | 28.6 | 53,754 | 0.10 | 53,649 | 2.06 | Sandfire Spice Company 55%, Mirage Caravan 45% | 1.9 | 0% | 20.0 |

Accepted bids only; auction win rate = rounds won / rounds bid on; price / wholesale = mean posted price over owned stores and ticks divided by the mean supplier price.

### Analysis

rule:bargain_hunter leads with mean net worth 448,292 and 1 wins in 10 seats, 2% above rule:sniper.
rule:high_bidder is last (mean 18,468, mean rank 18.7); 4 bots had seats that ended with no store.

23:20 EET | 20261205-2204-patrick-r5-diagnose-two_store | [spicerush-runner-0] journal batch 009 (games 21-40)
23:25 EET | 20261205-2204-patrick-r5-diagnose-two_store | [spicerush-runner-0] still running (19 min)
23:26 EET | 20261205-2204-patrick-r5-diagnose-two_store | [spicerush-runner-0] run end passed in 1229s, CU 0.44
23:26 EET | 20261205-2005-patrick-moerule-tests-bench | [spicerush-runner-0] run start commit=main runtime=t4 timeout=1200s
23:26 EET | 20261205-2005-patrick-moerule-tests-bench | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_moe_rule bot.training.tests.test_play_live bot.training.t
23:27 EET | 20261205-2005-patrick-moerule-tests-bench | [spicerush-runner-0] cmd 0 FAILED rc=1 after 52.2s
23:27 EET | 20261205-2005-patrick-moerule-tests-bench | [spicerush-runner-0] run end failed in 58s, CU 0.11
23:28 EET | 20261205-2006-patrick-moerule-train | [spicerush-runner-0] run start commit=main runtime=t4 timeout=3600s
23:28 EET | 20261205-2006-patrick-moerule-train | [spicerush-runner-0] cmd 0: python -m unittest bot.training.tests.test_moe_rule -v
23:28 EET | 20261205-2006-patrick-moerule-train | [spicerush-runner-0] cmd 1: python -m bot.training.moe_rule.train bench --games 2
23:29 EET | 20261205-2006-patrick-moerule-train | [spicerush-runner-0] cmd 2: python -m bot.training.moe_rule.train labels --out /content/moerule --minutes 14 --states 4
23:30 EET | 20261205-2006-patrick-moerule-train | [spicerush-runner-0] still running (2 min)
23:35 EET | 20261205-2006-patrick-moerule-train | [spicerush-runner-0] still running (7 min)
23:40 EET | 20261205-2006-patrick-moerule-train | [spicerush-runner-0] still running (12 min)
23:45 EET | 20261205-2006-patrick-moerule-train | [spicerush-runner-0] cmd 3: python -m bot.training.moe_rule.train warm --labels /content/moerule/labels.npz --out /content/moeru
23:45 EET | 20261205-2006-patrick-moerule-train | [spicerush-runner-0] run end queued in 1001s, CU 0.33
23:45 EET | - | [spicerush-runner-0] session stop (exit), 64.9 min, CU spent ~1.35
