"""The map of a live game, from the bot's log: store values and what to expect.

    python map_report.py LOGDIR      # a runs/live/<...> folder of a bot that has joined"""
import json
import sys
from pathlib import Path

state = None
for line in open(Path(sys.argv[1]) / "http.jsonl"):
    h = json.loads(line)
    if h["path"] == "/game/state" and h["status"] == 200:
        reply = h["reply"] if isinstance(h["reply"], dict) else json.loads(h["reply"])
        state = reply
        break
if not state:
    sys.exit("no game state in this log yet")
value, member = {}, {}
for z in state["zones"]:
    for s in z["storeIds"]:
        value[s] = value.get(s, 0) + z["population"] / len(z["storeIds"])
        member.setdefault(s, []).append(z["id"])
teams = len(state.get("teamDisplayNames") or {})
ranked = sorted(value, key=lambda s: -value[s])
cut = value[ranked[int(0.2 * (len(ranked) - 1))]]
print(f"{len(state['stores'])} stores, {len(state['zones'])} zones, {teams} teams "
      f"({len(state['stores']) / max(1, teams):.1f} stores per team), auction {state.get('auctionSettings')}")
print(f"stores in 2+ zones: {sum(len(z) > 1 for z in member.values())}; a first store worth waiting for: value >= {cut:.0f}")
for s in ranked[:12]:
    print(f"  store {s:3}  value {value[s]:4.0f}  zones {member[s]}")
for z in sorted(state["zones"], key=lambda z: z["id"]):
    print(f"  zone {z['id']:3}  population {z['population']:4}  stores {z['storeIds']}")
