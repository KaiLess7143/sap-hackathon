import json, random, statistics as st, sys, time
from pathlib import Path
from bot.training.simulator.engine import Engine
from bot.training.simulator.map_gen import random_map
from bot.training.simulator.map_loader import load_runtime_map
from bot.training.simulator.rival_styles import STYLES
from bot.training.tune_es import _play
import bot.training.simulator.apex_bot as ab
MAP = Path("openspec/changes/catalog-strategies/real-field/map.json")
ours = ["apex", "winner", "climber", "diana", "counter", "learner"]
out = []
t0 = time.time()
for seed in range(int(sys.argv[1])):
    gm = load_runtime_map(json.loads(MAP.read_text())) if seed % 2 == 0 else random_map(random.Random(seed), 20)
    e = Engine(gm, list(range(20)), starting_balance=100_000, playing_ticks=500, rng=random.Random(seed))
    order = ours[:]; random.Random(seed).shuffle(order)
    rest = (["strong", "sniper", "bargain_hunter", "queue_jumper", "monopoly_hunter", "rival_reader", "two_store"] * 3)[:20 - len(order)]
    names = order + rest
    bots = [STYLES[n](i) for i, n in enumerate(names)]
    spent = {}
    _play(e, bots)
    nw = {i: e.net_worth(i) if hasattr(e, "net_worth") else e.teams[i].balance for i in range(20)}
    srt = sorted(nw, key=lambda i: -nw[i])
    for i, n in enumerate(order):
        out.append({"seed": seed, "map": "real" if seed % 2 == 0 else "random", "bot": n, "net": nw[i], "rank": srt.index(i) + 1,
                    "stores": len(e.teams[i].owned_stores), "rating": round(st.mean([e.store_rating[s] for s in e.teams[i].owned_stores]), 3) if e.teams[i].owned_stores else 0})
json.dump(out, open("/private/tmp/claude-501/s/940386876628/scratchpad/bench_v3.json", "w"))
for n in ours:
    r = [x for x in out if x["bot"] == n]
    print(f"{n:8s} medie {st.mean(x['net'] for x in r):>10,.0f} median {st.median(x['net'] for x in r):>10,.0f} loc {st.mean(x['rank'] for x in r):.1f} top7 {sum(x['rank']<=7 for x in r)}/{len(r)}")
print("sec", round(time.time() - t0))
