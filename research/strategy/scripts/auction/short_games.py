"""Short games: max contract duration floor(0.1*T) -> D=1 for T<20 (no delivery
ever), D=2 for 20<=T<30 (1 delivery per 2 paid ticks), D=3 for 30<=T<40...
Verifies in the validated engine with a monopoly Ginger Salt Shop.

Run: PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref" python short_games.py
"""
from common import GAME_MAP, START_CASH, Operator, OperatorCfg, make_engine, run_playing, max_duration, PLAYING

sid = next(s.id for s in GAME_MAP.stores if s.name == "Ginger Salt Shop")

# 1) T=16: try to force a duration-1 contract and look for deliveries
eng = make_engine([0], 16, {sid: 0})
eng.phase = PLAYING
eng.set_price(0, sid, 44)
cid = eng.sign_contract(0, sid, 1, 200, 18, 1)
delivered = 0
while eng.phase == PLAYING:
    eng.step_tick()
    delivered = max(delivered, eng.store_stock[sid])
print(f"T=16: max duration={max_duration(16)}, contract id={cid}, status={eng.teams[0].contracts[cid].status}, "
      f"max stock ever={delivered}, net worth={eng.net_worth(0):,} (paid {200*18:,} for nothing)")

print("| T | max D | monopoly Ginger profit (sim) |")
print("|---|---|---|")
for T in (16, 19, 20, 25, 29, 30, 40, 50, 100):
    eng = make_engine([0], T, {sid: 0})
    op = Operator(0, OperatorCfg(duration_cap=10))
    run_playing(eng, [op])
    print(f"| {T} | {max_duration(T)} | {eng.net_worth(0) - START_CASH:,} |")
