"""Print a scripted local trace (not an automatic server comparison).

For automated comparison with the pinned Java services, run
python -m bot.training.reference_validate --upstream ../SpiceRush.
"""
from __future__ import annotations

from .simulator.engine import AUCTION, Engine
from .simulator.map_loader import load_map


def run_scenario(playing_ticks: int = 20) -> None:
    game_map = load_map()
    import random
    engine = Engine(game_map, team_ids=[0, 1], starting_balance=100_000,
                     playing_ticks=playing_ticks, rng=random.Random(42))

    print("=== AUCTION ===")
    while engine.phase == AUCTION:
        bids = {}
        for team_id in (0, 1):
            bids[team_id] = 1 if len(engine.teams[team_id].owned_stores) < 2 else None
        result = engine.step_auction_round(bids)
        print(f"  store {result['store_id']:2d} -> winner {result['winner']}")

    print(f"\nOwnership after auction: team0={engine.teams[0].owned_stores} team1={engine.teams[1].owned_stores}")

    print("\n=== PLAYING ===")
    signed = {0: False, 1: False}
    for t in range(playing_ticks):
        for team_id in (0, 1):
            team = engine.teams[team_id]
            if not team.owned_stores:
                continue
            store_id = next(iter(team.owned_stores))
            if not signed[team_id]:
                supplier = game_map.suppliers[0]
                duration = engine.max_duration_ticks()
                engine.sign_contract(team_id, store_id, supplier.id, 10, supplier.price_per_unit, duration)
                engine.set_price(team_id, store_id, round(supplier.price_per_unit * 1.2))
                signed[team_id] = True
        engine.step_tick()
        nw0, nw1 = engine.net_worth(0), engine.net_worth(1)
        print(f"  tick {engine.tick:3d} | team0 nw={nw0:9.1f} bal={engine.teams[0].balance:9.1f} "
              f"| team1 nw={nw1:9.1f} bal={engine.teams[1].balance:9.1f}")

    print(f"\nFinal: team0={engine.net_worth(0):.1f}  team1={engine.net_worth(1):.1f}")


if __name__ == "__main__":
    run_scenario()
