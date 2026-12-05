import random
import unittest

from bot.training.env_v6 import NO_STORE_PENALTY, SpiceRushV6Env, auction_step_ms
from bot.training.interface import FLAT_DIM, HEADS
from bot.training.simulator.engine import AUCTION, PLAYING, Engine
from bot.training.simulator.map_loader import load_map
from bot.training.simulator.rules import GameRules

ROSTER = ["rule:strong", "rule:multi_supplier", "rule:high_bidder", "rule:price_cutter"]


def pick(rng, mask):
    return rng.choice([i for i, ok in enumerate(mask) if ok])


def sample(rng, info):
    """Random action that must respect the masks."""
    m = info["masks"]
    if info["phase"] == AUCTION:
        store = pick(rng, m["store"])
        return {"store": store, "bid": pick(rng, info["bid_mask"](store))}
    a = {h: pick(rng, m[h]) for h in ("price", "contract", "markup", "quantity", "duration")}
    a["supplier"] = pick(rng, m["supplier"]) if any(m["supplier"]) else 0
    return a


class EnvV6Tests(unittest.TestCase):
    def test_random_masked_learner_and_reward_sum(self):
        env, rng = SpiceRushV6Env(ROSTER, seed=1), random.Random(0)
        seats = set()
        for _ in range(3):
            obs, info = env.reset()
            seats.add(env.seat)
            total, done, phases = 0.0, False, set()
            while not done:
                self.assertEqual(len(obs.flat), FLAT_DIM)
                phases.add(info["phase"])
                if info["phase"] == PLAYING:
                    self.assertIn(info["slot"], (0, 1))
                for head, mask in info["masks"].items():
                    self.assertEqual(len(mask), HEADS[head])
                obs, r, done, info = env.step(sample(rng, info))
                total += r
            e = env.engine
            penalty = 0 if e.teams[env.seat].owned_stores else NO_STORE_PENALTY
            self.assertAlmostEqual(total, (e.net_worth(env.seat) - 100000) / 1000 - penalty, places=6)
            self.assertEqual(phases, {AUCTION, PLAYING} if e.teams[env.seat].owned_stores else {AUCTION})
        self.assertGreater(len(seats), 1)

    def test_auction_cadence(self):
        e = Engine(load_map(), list(range(20)), rng=random.Random(0), rules=GameRules(auction_round_duration_ms=10000))
        steps = []
        while e.phase == AUCTION and e.now_ms < 10000:
            s = auction_step_ms(e)
            steps.append(s)
            e.advance_auction(s)
        self.assertEqual(steps, [1000] * 9 + [250] * 4)


if __name__ == "__main__":
    unittest.main()
