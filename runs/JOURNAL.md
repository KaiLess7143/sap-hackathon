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
