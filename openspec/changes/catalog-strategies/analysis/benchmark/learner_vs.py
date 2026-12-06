import json, random, statistics as st, sys
from pathlib import Path
from bot.training.simulator.engine import Engine
from bot.training.simulator.map_gen import random_map
from bot.training.simulator.map_loader import load_runtime_map
from bot.training.simulator.rival_styles import STYLES
from bot.training.tune_es import _play
from bot.training.simulator.learner_bot import LearnerLive
class Open(LearnerLive):
    def __init__(self, t, **o):
        super().__init__(t, **o); self.g["bid_mode"] = "open"; self.cfg["timing"] = "open"
class Full(LearnerLive):
    def __init__(self, t, **o):
        super().__init__(t, **o); self.cfg["step_frac"] = 10.0
class Tree(Open):
    def __init__(self, t, **o):
        super().__init__(t, **o); self.g["price_mode"] = "tree"
STYLES.update(l_open=Open, l_full=Full, l_tree=Tree)
MAP = Path("openspec/changes/catalog-strategies/real-field/map.json")
ours = sys.argv[2].split(",")
res = {n: [] for n in ours}; nostore = {n: 0 for n in ours}; rank = {n: [] for n in ours}
for seed in range(int(sys.argv[1])):
    gm = load_runtime_map(json.loads(MAP.read_text())) if seed % 2 == 0 else random_map(random.Random(seed), 20)
    e = Engine(gm, list(range(20)), starting_balance=100_000, playing_ticks=500, rng=random.Random(seed))
    order = ours[:]; random.Random(seed).shuffle(order)
    rest = (["strong", "apex", "winner", "climber"] * 5)[:20 - len(order)]
    names = order + rest
    bots = [STYLES[names[i]](i) for i in range(20)]
    _play(e, bots)
    nw = {i: e.net_worth(i) if hasattr(e, "net_worth") else e.teams[i].balance for i in range(20)}
    srt = sorted(nw, key=lambda i: -nw[i])
    for i, n in enumerate(order):
        res[n].append(nw[i]); rank[n].append(srt.index(i) + 1); nostore[n] += not e.teams[i].owned_stores
for n in ours:
    print(f"{n:8s} medie {st.mean(res[n]):>10,.0f}  loc mediu {st.mean(rank[n]):.1f}  fara magazin {nostore[n]}")
