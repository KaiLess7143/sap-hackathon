# 20261205-2027-patrick-r0-smoke

state: running
commit: main
runtime: t4
gpu: Tesla T4 (15360 MB)
vcpus: 2
ram_mb: 12975
wall_time_s: 0
cu_spent: ?
author: patrick
why: R0 smoke test of the Colab runner

## Commands
- `nvidia-smi --query-gpu=name,memory.total --format=csv`
- `python -c "import torch;print(torch.cuda.is_available())"`
- `free -g`
- `nproc`
