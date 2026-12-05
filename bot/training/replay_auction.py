"""Replay a live server auction in the simulator and compare store by store.

usage: python -m bot.training.replay_auction SPECTATOR_SSE_LOG MATCH_LOG [decision_ms]
SPECTATOR_SSE_LOG: `curl -sN /stream -H "X-Api-Key: <spectator key>"` captured during the match.
MATCH_LOG: stdout of `python -m bot.training.live match`.
"""
import json
import random
import sys
from collections import Counter

from bot.training.simulator.engine import AUCTION, Engine
from bot.training.simulator.map_loader import load_map
from bot.training.simulator.rival_styles import STYLES
from bot.training.simulator.rules import GameRules

sse_path, match_path = sys.argv[1], sys.argv[2]
decision_ms = int(sys.argv[3]) if len(sys.argv) > 3 else 500

# Live auction: final state of each round, in server order.
rounds, event = {}, None
for line in open(sse_path):
    line = line.rstrip("\n")
    if line.startswith("event:"):
        event = line[6:]
    elif line.startswith("data:") and event == "auction":
        d = json.loads(line[5:])
        rounds[d["roundId"]] = d
live = [rounds[k] for k in sorted(rounds)]

# Team -> bot from the match's final leaderboard lines.
team_bot = {}
for line in open(match_path):
    parts = line.split()
    if len(parts) >= 5 and parts[0] == "Team" and parts[3].startswith("score="):
        team_bot[f"Team {parts[1]}"] = parts[2]
    elif len(parts) >= 6 and parts[0] == "Training" and parts[4].startswith("score="):
        team_bot[" ".join(parts[:3])] = parts[3]
teams = sorted(team_bot)
seat = {t: i for i, t in enumerate(teams)}

game_map = load_map()
by_name = {s.name: s.id for s in game_map.stores}
order = [by_name[r["storeName"]] for r in live]
engine = Engine(game_map, list(range(len(teams))), starting_balance=100000, playing_ticks=50,
                rng=random.Random(0), rules=GameRules(auction_round_duration_ms=10000),
                auction_order=order)
bots = [STYLES[team_bot[t]](seat[t]) for t in teams]
rng = random.Random(0)
while engine.phase == AUCTION:
    requests = []
    for bot in bots:
        sid, amount = bot.decide_auction(engine)
        r = engine.round_for_store(sid)
        if r and amount is not None:
            requests.append((bot.team_id, r.id, amount))
    rng.shuffle(requests)
    for team_id, rid, amount in requests:
        engine.submit_bid(team_id, rid, amount)
    engine.advance_auction(decision_ms)

sim = {r.store_id: r for r in engine.auction_rounds.values()}
print(f"{'store':<28}{'live winner':<26}{'live $':>8}  {'sim winner':<26}{'sim $':>8}")
same = 0
for r in live:
    sid = by_name[r["storeName"]]
    lw = r["currentLeader"] if r["winOutcome"] in ("HIGH_BIDDER", "FALLBACK") else None
    sr = sim[sid]
    sw = teams[sr.winner[0]] if sr.winner else None
    same += (team_bot.get(lw) == team_bot.get(sw))
    fmt = lambda t: f"{t} ({team_bot.get(t, '-')})" if t else "-"
    print(f"{r['storeName'][:27]:<28}{fmt(lw)[:25]:<26}{r['currentHighBid'] if lw else 0:>8}  "
          f"{fmt(sw)[:25]:<26}{sr.winner[1] if sr.winner else 0:>8}")
live_owned = Counter(r["currentLeader"] for r in live if r["winOutcome"] in ("HIGH_BIDDER", "FALLBACK"))
sim_owned = Counter(teams[r.winner[0]] for r in sim.values() if r.winner)
print(f"\nsame winning style: {same}/{len(live)} stores")
print(f"teams without a store: live {len(teams) - len(live_owned)}/{len(teams)}, "
      f"sim {len(teams) - len(sim_owned)}/{len(teams)}")
for style in sorted(set(team_bot.values())):
    members = [t for t in teams if team_bot[t] == style]
    print(f"  {style:<18} live DNQ {sum(t not in live_owned for t in members)}/{len(members)}"
          f"   sim DNQ {sum(t not in sim_owned for t in members)}/{len(members)}")
