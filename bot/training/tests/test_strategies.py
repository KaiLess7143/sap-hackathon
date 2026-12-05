"""Smoke test for the strategy catalog (openspec/changes/catalog-strategies, task 2.3)."""
import random
import unittest

from bot.training.simulator.engine import AUCTION, PLAYING, Engine
from bot.training.simulator.map_loader import load_map
from bot.training.simulator.rival_styles import CATALOG, STYLES
from bot.training.simulator.rules import GameRules
from bot.training.tournament.common import BACKGROUND_STYLES, Game

SEEDS = range(20)
MAP = load_map()


def play(name, seed, test):
    """One 20-team default-map game, 10 s rounds. Returns whether the bot won a store."""
    rng = random.Random(seed)
    names = [name] + [BACKGROUND_STYLES[(i + seed) % len(BACKGROUND_STYLES)] for i in range(19)]
    rng.shuffle(names)
    engine = Engine(MAP, list(range(20)), playing_ticks=100, rng=rng,
                    rules=GameRules(auction_round_duration_ms=10000))
    bots = [STYLES[n](i) for i, n in enumerate(names)]
    me = names.index(name)
    sign, price, cancel = engine.sign_contract, engine.set_price, engine.cancel_contract

    def checked_sign(team, store, supplier, quantity, offered, duration):
        if team == me:
            free = MAP.suppliers[supplier].capacity_per_tick - engine.supplier_used_capacity[supplier]
            test.assertLessEqual(quantity, free, f"{name}: order exceeds free supplier capacity")
        result = sign(team, store, supplier, quantity, offered, duration)
        if team == me:
            test.assertIsNotNone(result, f"{name}: rejected contract")
        return result

    def checked_price(team, store, value):
        result = price(team, store, value)
        if team == me:
            test.assertTrue(result, f"{name}: rejected price {value!r}")
        return result

    def checked_cancel(team, contract):
        result = cancel(team, contract)
        if team == me:
            test.assertIsNotNone(result, f"{name}: rejected cancel")
        return result

    engine.sign_contract, engine.set_price, engine.cancel_contract = checked_sign, checked_price, checked_cancel
    while engine.phase == AUCTION:
        requests = []
        for bot in bots:
            store, amount = bot.decide_auction(engine)
            auction = engine.round_for_store(store)
            if auction and amount is not None:
                requests.append((bot.team_id, auction.id, amount))
        rng.shuffle(requests)
        for team, round_id, amount in requests:
            ok = engine.submit_bid(team, round_id, amount)
            if team == me and not ok:  # being outbid in the same step is normal
                test.assertIn(engine.last_bid_error, ("BID_TOO_LOW",), f"{name}: rejected bid")
        engine.advance_auction(1000)
    while engine.phase == PLAYING:
        for bot in bots:
            bot.act_playing(engine)
        engine.step_tick()
    return bool(engine.teams[me].owned_stores)


class StrategyTests(unittest.TestCase):
    def test_catalog_bots_qualify_without_rejected_actions(self):
        for name in CATALOG:
            with self.subTest(bot=name):
                self.assertGreaterEqual(sum(play(name, seed, self) for seed in SEEDS), 18)

    def test_catalog_bots_qualify_through_the_shared_interface(self):
        # The tournament and the expert datagen drive teachers through InterfaceBot.
        for name in CATALOG:
            with self.subTest(bot=name):
                qualified = 0
                for seed in SEEDS:
                    specs = [f"rule:{name}"] + [f"rule:{BACKGROUND_STYLES[(i + seed) % len(BACKGROUND_STYLES)]}"
                                                for i in range(19)]
                    qualified += bool(Game(seed, specs).run().teams[0].owned_stores)
                self.assertGreaterEqual(qualified, 18)


if __name__ == "__main__":
    unittest.main()
