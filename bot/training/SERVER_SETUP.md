# Setup pe serverul GPU (4GB)

Comenzi de rulat pe server (de către agentul AI de acolo), ca să tragă codul
și să pornească antrenarea descrisă în [PLAN.md](PLAN.md) /
[README.md](README.md).

## 1. Clonează sau actualizează repo-ul

Prima dată:

```bash
git clone https://github.com/KaiLess7143/sap-hackathon.git
cd sap-hackathon
```

Dacă repo-ul e deja clonat pe server:

```bash
cd sap-hackathon
git checkout main
git pull
```

## 2. Instalează dependențele (PyTorch cu CUDA)

```bash
cd bot/training
python3 -m venv .venv && source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

Dacă `pip install torch` din `requirements.txt` instalează varianta CPU-only
pe acel server, instalează explicit build-ul CUDA potrivit versiunii de
driver NVIDIA de pe server (vezi https://pytorch.org/get-started/locally/),
apoi verifică:

```bash
python3 -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

Trebuie să printeze `True` și numele GPU-ului. Dacă dă `False`, antrenarea
va rula pe CPU (mult mai lent) — nu continua la pasul 4 până nu merge CUDA.

## 3. Smoke test rapid (CPU sau GPU, câteva secunde)

Din rădăcina repo-ului (`sap-hackathon/`), nu din `bot/training/`:

```bash
cd ../..   # înapoi în sap-hackathon/
python3 -m bot.training.sim_validate
python3 -m bot.training.train --config bot/training/configs/smoke.yaml
```

Dacă ambele rulează fără erori (vezi linii `update N | ...`), mergi la
antrenarea reală.

## 4. Antrenarea reală (câteva ore, pe GPU)

Rulează într-o sesiune `tmux`/`screen` ca să supraviețuiască unei deconectări SSH:

```bash
tmux new -s spicerush-training
source bot/training/.venv/bin/activate
python3 -m bot.training.train --config bot/training/configs/default.yaml
```

Detach cu `Ctrl+b d`, reconectează cu `tmux attach -t spicerush-training`.

- Editează `bot/training/configs/default.yaml` înainte de pornire dacă
  vrei alt `total_updates` (durata) sau `ppo.num_envs` (mai mare dacă GPU-ul
  ține, pentru throughput mai bun).
- Checkpoint-uri salvate periodic în `bot/training/checkpoints/` — **nu sunt
  comise în git** (sunt în `.gitignore`), trebuie copiate manual de pe server
  (`scp`/`rsync`) când vrei să le aduci înapoi local.
- Dacă antrenarea se întrerupe (SSH pică, server restart):
  ```bash
  python3 -m bot.training.train --config bot/training/configs/default.yaml \
    --resume bot/training/checkpoints/latest.pt
  ```

## 5. Verifică rezultatul

```bash
python3 -m bot.training.eval --checkpoint bot/training/checkpoints/latest.pt --episodes 50
```

Dacă `mean rank` e constant ultimul loc, politica încă nu a învățat nimic
util — lasă antrenarea să mai ruleze. Dacă urcă aproape de primul loc, merită
să aduci checkpoint-ul local și să treci la validarea față de serverul real
(secțiunea „Validare față de serverul real” din [README.md](README.md)).

## 6. Adu checkpoint-ul local

De pe laptopul tău:

```bash
scp user@server:/path/to/sap-hackathon/bot/training/checkpoints/latest.pt .
```

(înlocuiește `user@server:/path/to/...` cu adresa reală a serverului).
