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
