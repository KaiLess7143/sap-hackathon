"""Golden check: same seeds give identical final (net worth, rank) per team after sim speed-ups.

Goldens were recorded on commit 7a7f78e (before the speed-ups) with bot.training.sim_bench.run.
"""
import unittest

from bot.training.sim_bench import run
from bot.training.simulator.engine import Engine
from bot.training.simulator import rival_styles as rs

GOLD = {"100": [[116846, 8], [65519, 15], [87477, 13], [136160, 5], [123403, 7], [22739, 16], [112128, 10], [132530, 6], [96701, 12], [137838, 4], [150924, 3], [109619, 11], [100000, 20], [100000, 20], [100000, 20], [175262, 1], [112800, 9], [73989, 14], [167545, 2], [100000, 20]],
        "101": [[143982, 1], [117527, 7], [118846, 6], [109766, 9], [59683, 13], [120938, 5], [4, 20], [124054, 2], [99102, 10], [10, 19], [434, 17], [5287, 16], [10513, 15], [33906, 14], [121538, 3], [121178, 4], [26, 18], [61184, 12], [97979, 11], [114239, 8]],
        "102": [[118649, 6], [21619, 14], [47, 18], [109244, 11], [114434, 7], [114086, 9], [17892, 15], [80, 17], [2, 20], [128079, 2], [114331, 8], [4946, 16], [3, 19], [146439, 1], [122119, 4], [112464, 10], [118875, 5], [105786, 13], [127436, 3], [109184, 12]],
        "103": [[26501, 11], [64653, 9], [204292, 1], [16145, 13], [169160, 2], [150374, 5], [19733, 12], [138298, 7], [20, 16], [138541, 6], [100000, 20], [100000, 20], [164799, 4], [56997, 10], [1514, 15], [2637, 14], [100000, 20], [11, 17], [168541, 3], [105175, 8]]}  # {seed: [[net_worth, rank] x 20]}; DIGEST of 20 games 62c20377481ebd11


def old_best_price(engine, customers, unit_cost, cap):
    def willing(price):
        frac = max(0.0, 1 - price / engine._reservation_price) if price > 0 else 1.0
        return sum(rs.java_round(rs.java_round(c * engine.rules.demand_per_customer) * frac) for c in customers)
    return max(range(1, int(engine._reservation_price) + 1), key=lambda p: (p - unit_cost) * min(willing(p), cap))


class SimEquivalence(unittest.TestCase):
    def test_games_match_golden(self):
        res = run(range(100, 100 + len(GOLD)))
        for seed, rows in GOLD.items():
            self.assertEqual([list(r) for r in res[int(seed)]], rows, f"seed {seed}")

    def test_best_price_matches_reference(self):
        from bot.training.simulator.map_loader import load_map
        e = Engine(load_map(), list(range(4)))
        for customers in ([0], [10, 30], [100, 250, 7], [5000, 0, 1]):
            for cost in (1, 12.5, 40):
                for cap in (1, 50, 10**6):
                    self.assertEqual(rs._best_price(e, customers, cost, cap), old_best_price(e, customers, cost, cap))


if __name__ == "__main__":
    unittest.main()
