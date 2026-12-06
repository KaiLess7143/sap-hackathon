import os
import random
import tempfile
import time
import unittest

import torch

from bot.training import interface
from bot.training.experts.policy import ExpertPolicy
from bot.training.live_v6 import LiveV6Bot, V6Agent, build_bot, make_agent, measure_rtt, snipe_delta_ms
from bot.training.moe.model import MoEPolicy
from bot.training.simulator.engine import AUCTION, PLAYING, Engine
from bot.training.simulator.map_loader import load_map
from bot.training.simulator.rival_styles import STYLES
from bot.training.simulator.rules import GameRules
from bot.training.tournament.common import Game

TMP = tempfile.mkdtemp()


def save(kind: str) -> str:
    torch.manual_seed(0)  # untrained tiny nets
    if kind == "moe":
        payload = MoEPolicy([ExpertPolicy(16), ExpertPolicy(16)], ["a", "b"]).to_payload()
    else:
        payload = ExpertPolicy(16).to_payload(strategy="tiny")
    path = os.path.join(TMP, f"{kind}.pt")
    torch.save(payload, path)
    return path


def sim(teams=4, ticks=6):
    return Engine(load_map(), list(range(teams)), starting_balance=100000, playing_ticks=ticks,
                  rng=random.Random(1), rules=GameRules(auction_round_duration_ms=10000))


class Boom:
    team_id = 0

    def decide_auction(self, engine):
        raise RuntimeError("boom")

    act_playing = decide_auction


class Slow:
    team_id = 0

    def decide_auction(self, engine):
        time.sleep(0.01)
        return None, None

    def act_playing(self, engine):
        time.sleep(0.01)


class Recorder:
    team_id = 0

    def __init__(self):
        self.calls = []

    def decide_auction(self, engine):
        self.calls.append("auction")
        return 0, 7

    def act_playing(self, engine):
        self.calls.append("playing")


class AgentTests(unittest.TestCase):
    def test_checkpoints_decide_legal_actions(self):
        for kind in ("moe", "expert"):
            agent = V6Agent.load(save(kind), 0)
            e = sim()
            sid, amount = agent.decide_auction(e)
            if amount is not None:
                self.assertIn(amount, interface.bid_amounts(e, 0, sid))
            e.phase, e.teams[0].owned_stores = PLAYING, {0}
            agent.act_playing(e)
            self.assertIn(e.store_price[0], range(0, 10_000))

    def test_wrong_kind_and_bad_spec(self):
        torch.save({"kind": "baseline"}, os.path.join(TMP, "b.pt"))
        with self.assertRaises(ValueError):
            V6Agent.load(os.path.join(TMP, "b.pt"), 0)
        with self.assertRaises(SystemExit):
            make_agent("rule:nope", 0)


class FallbackTests(unittest.TestCase):
    def bot(self, primary, **kw):
        logs = []
        return LiveV6Bot(0, primary, Recorder(), log=logs.append, **kw), logs

    def test_exception_falls_back_on_the_same_decision(self):
        bot, logs = self.bot(Boom())
        self.assertEqual(bot.decide_auction(sim()), (0, 7))
        bot.act_playing(sim())
        self.assertEqual(bot.fallback.calls, ["auction", "playing"])
        self.assertTrue(any("fallback:" in m and "boom" in m for m in logs))

    def test_capacity_error_falls_back(self):
        e = sim(teams=40)  # 39 rivals > MAX_RIVALS
        bot, logs = self.bot(V6Agent.load(save("moe"), 0))
        bot.prepare(e)
        self.assertIn("capacity", bot.fallback_reason)
        self.assertEqual(bot.decide_auction(e), (0, 7))
        # without prepare(): the encoder raises InterfaceCapacityError on the first decision
        bot, _ = self.bot(V6Agent.load(save("moe"), 0))
        self.assertEqual(bot.decide_auction(e), (0, 7))
        self.assertIn("InterfaceCapacityError", bot.fallback_reason)

    def test_two_late_decisions_fall_back(self):
        bot, logs = self.bot(Slow(), auction_budget_ms=1)
        bot.decide_auction(sim())
        self.assertIsNone(bot.fallback_reason)
        bot.decide_auction(sim())
        self.assertIn("two late", bot.fallback_reason)
        self.assertEqual(bot.decide_auction(sim()), (0, 7))

    def test_bad_checkpoint_plays_the_fallback(self):
        path = os.path.join(TMP, "junk.pt")
        with open(path, "wb") as f:
            f.write(b"junk")
        logs = []
        bot = build_bot(f"moe:{path}", 0, log=logs.append)
        self.assertIn("load failed", bot.fallback_reason)
        self.assertTrue(any(m.startswith("fallback: champion") for m in logs))
        self.assertIsInstance(bot.active, STYLES["champion"])


class TimingTests(unittest.TestCase):
    def test_delta_from_rtt(self):
        self.assertEqual(snipe_delta_ms([5.0] * 20), 40)
        self.assertEqual(snipe_delta_ms([5.0] * 19 + [100.0]), 120)

    def test_measure_rtt_makes_n_gets(self):
        class C:
            n = 0

            def get(self, path):
                C.n += 1
        self.assertEqual(len(measure_rtt(C(), 20)), 20)
        self.assertEqual(C.n, 20)

    def test_snipe_window(self):
        e = sim()
        r = e.open_rounds[0]
        bot = LiveV6Bot(0, Recorder(), Recorder(), log=lambda m: None)
        bot.delta_ms = 40  # lead defaults to 20 ms, so the snipe fires at ends - 60
        for left, due in ((2000, True), (1000, True), (500, False), (100, False), (59, True), (1, False)):
            e.now_ms = r.ends_at_ms - left
            self.assertEqual(bot.auction_due(e), due, left)
        e.now_ms = r.ends_at_ms - 59
        bot.decide_auction(e)
        self.assertFalse(bot.auction_due(e))  # one snipe per round
        e.now_ms = r.ends_at_ms - 5000
        self.assertEqual(bot.wake_in(e), 0.2)

    def test_winner_times_its_own_bids_even_with_no_snipe(self):
        game_map = load_map()
        best = max((s for s in game_map.stores if s.zone_ids),
                   key=lambda s: sum(game_map.zones[z].population / len(game_map.zones[z].store_ids) for z in s.zone_ids))
        order = [best.id] + [s.id for s in game_map.stores if s.id != best.id]
        e = Engine(game_map, list(range(4)), starting_balance=100000, playing_ticks=6,
                   rng=random.Random(1), rules=GameRules(auction_round_duration_ms=10000), auction_order=order)
        r = e.open_rounds[0]
        bot = build_bot("rule:winner", 0, log=lambda m: None)
        bot.set_open_bidding(True)
        e.now_ms = r.ends_at_ms - 5000
        self.assertFalse(bot.auction_due(e))  # nothing before the window
        self.assertEqual(bot.wake_in(e), 0.03)
        e.now_ms = r.ends_at_ms - 1500
        self.assertTrue(bot.auction_due(e))
        sid, amount = bot.decide_auction(e)
        self.assertEqual((sid, amount), (r.store_id, 1500))  # a step, not the cap
        self.assertFalse(bot.auction_due(e))  # one decision per state
        e.now_ms = r.ends_at_ms - 350
        self.assertTrue(bot.auction_due(e))  # a second look in the same round


class GameTests(unittest.TestCase):
    def test_moe_plays_a_whole_simulated_game(self):
        for spec in ("moe", "expert"):
            game = Game(3, ["rule:strong"] * 4, playing_ticks=5)
            logs = []
            bot = build_bot(f"{spec}:{save(spec)}", 0, log=logs.append)
            game.bots[0] = bot
            engine = game.run()
            self.assertIsNone(bot.fallback_reason)
            self.assertGreater(len(bot.latency["playing"]), 0)
            self.assertIn("playing n=", bot.summary())
            self.assertEqual(engine.phase, "FINISHED")


if __name__ == "__main__":
    unittest.main()
