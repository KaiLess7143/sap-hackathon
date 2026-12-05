"""Tests for the parameter MLP, the random maps and the tuner (tune-strategy-bots)."""
import argparse
import random
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from bot.training.param_mlp import ParamMLP, TunedBot, param_space
from bot.training.rival_memory_features import FEATURE_COUNT
from bot.training.simulator.engine import Engine
from bot.training.simulator.map_gen import random_map
from bot.training.simulator.rival_styles import CATALOG, STYLES
from bot.training import tune_es
from bot.training.tune_es import Mirror, _bias_slice, _play, play_series, tune


class ParamMLPTests(unittest.TestCase):
    def test_new_network_gives_the_bot_defaults_for_any_input(self):
        rng = np.random.default_rng(0)
        for name in CATALOG:
            space = param_space(name)
            net = ParamMLP(space)
            for _ in range(5):
                values = net.step(rng.normal(size=FEATURE_COUNT) * 3)
                self.assertEqual(values, {p.name: p.default for p in space}, name)

    def test_bias_slice_moves_the_parameters(self):
        space = param_space("champion")
        net = ParamMLP(space)
        weights = net.get()
        weights[_bias_slice(space)] = 10.0
        net.set(weights)
        values = net.step(np.zeros(FEATURE_COUNT))
        for p in space:
            self.assertAlmostEqual(values[p.name], p.high, places=5, msg=p.name)

    def test_save_and_load_keep_the_output(self):
        net = ParamMLP(param_space("monopoly_hunter"))
        net.set(net.get() + np.random.default_rng(1).normal(0, 0.1, net.get().size))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "m.json"
            net.save(path, "monopoly_hunter")
            loaded, name = ParamMLP.load(path)
        self.assertEqual(name, "monopoly_hunter")
        x = np.linspace(0, 1, FEATURE_COUNT)
        net.reset()
        first, second = net.step(x), loaded.step(x)
        for key in first:
            self.assertAlmostEqual(first[key], second[key], places=3)

    def test_untrained_tuned_bot_plays_exactly_like_the_rule_bot(self):
        def worths(tuned):
            game_map = random_map(random.Random(7), 8)
            engine = Engine(game_map, list(range(8)), playing_ticks=60, rng=random.Random(3))
            bots = [STYLES[CATALOG[i]](i) for i in range(8)]
            if tuned:
                bots[0] = TunedBot(CATALOG[0], 0, ParamMLP(param_space(CATALOG[0])))
            _play(engine, bots)
            return [engine.net_worth(i) for i in range(8)]

        self.assertEqual(worths(False), worths(True))


class MapAndSeriesTests(unittest.TestCase):
    def test_random_maps_are_playable(self):
        for seed in range(200):
            rng = random.Random(seed)
            game_map = random_map(rng, rng.randint(8, 24))
            self.assertTrue(all(store.zone_ids for store in game_map.stores))
            self.assertTrue(all(zone.store_ids for zone in game_map.zones))
            self.assertLessEqual(len(game_map.stores), 32)

    def test_series_is_deterministic_and_bounded(self):
        weights = ParamMLP(param_space("champion")).get()
        first = play_series(("champion", weights, 123, {}))
        self.assertEqual(first, play_series(("champion", weights, 123, {})))
        self.assertEqual(len(first["percentiles"]), 3)
        self.assertTrue(-1.5 <= first["score"] <= 1.5)

    def test_one_generation_validates_and_a_rerun_skips(self):
        class SerialPool:
            jobs = 0

            def map(self, function, jobs, chunksize=1):
                self.jobs += len(jobs)
                return [function(job) for job in jobs]

        with tempfile.TemporaryDirectory() as folder, mock.patch.object(tune_es, "TUNED_DIR", Path(folder) / "tuned"):
            (Path(folder) / "tuned").mkdir()
            args = argparse.Namespace(out=folder, gen_a=1, gen_b=0, population=2, series=1, pairs=1, validation=2)
            pool = SerialPool()
            tune(pool, "two_store", args, {}, time.time(), Mirror(None))  # no time left: still one generation
            self.assertEqual(pool.jobs, 2 + 2 * 2)
            report = (Path(folder) / "two_store.md").read_text()
            self.assertIn("1 generations of A, 0 of B", report)
            self.assertNotIn("| phase_b", report)
            tune(pool, "two_store", args, {}, time.time() + 60, Mirror(None))
            self.assertEqual(pool.jobs, 6)


if __name__ == "__main__":
    unittest.main()
