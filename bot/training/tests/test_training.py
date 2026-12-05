import unittest
from dataclasses import asdict
from unittest.mock import patch
import torch
from torch import nn
from bot.training.env import SpiceRushEnv, OBS_DIM, MAX_RIVALS, RIVAL_FEATURES, NO_STORE_PENALTY, encode_observation, validate_training_map, bid_from_auction_action
from bot.training.policy import SpiceRushPolicy, ActionSpaceSizes, sample_action_batch, log_prob_of
from bot.training.ppo import normalize_advantages_by_phase
from bot.training.simulator.rules import GameRules
from bot.training.checkpoint import validate_checkpoint, map_fingerprint
from bot.training.migrate_v4_to_v5 import transfer_policy
from bot.training.simulator.rules import REFERENCE_REVISION, SIMULATOR_VERSION
from bot.training.simulator.heuristic_bot import HeuristicBot
from bot.training.simulator.strong_bot import StrongBot
from bot.training.simulator.rival_styles import STYLES, AdaptiveBot, MultiSupplier
from bot.training.simulator.map_loader import load_map
from bot.training.simulator.heuristic_bot import VARIED_CONFIGS
from bot.training.compare import run_episode, paired_difference, competitive_score
from bot.training.expert import expert_action
from bot.training.league import League
from bot.training.tests.test_simulator import small_map, playing


class TrainingTests(unittest.TestCase):
    def test_phase_advantage_normalization_preserves_playing_signal(self):
        advantages = torch.tensor([[-300.0, 0.0], [1.0, -1.0], [1.0, -1.0]])
        global_scale = (advantages - advantages.mean()) / advantages.std()
        separate = normalize_advantages_by_phase(advantages, [True, False, False])
        self.assertLess(global_scale[1:].std(unbiased=False).item(), 0.1)
        self.assertAlmostEqual(separate[1:].std(unbiased=False).item(), 1.0)
        self.assertAlmostEqual(separate[1:].mean().item(), 0.0)

    def test_paired_score_difference_uses_matched_episodes(self):
        mean, se, wins = paired_difference([(10, 1, True), (20, 1, True), (30, 1, True)],
                                           [(7, 1, True), (18, 1, True), (33, 1, True)])
        self.assertAlmostEqual(mean, 2 / 3)
        self.assertGreater(se, 0)
        self.assertEqual(wins, 2)

    def test_no_store_candidate_loses_to_qualified_candidate(self):
        self.assertEqual(competitive_score(100_000, False), -200_000)
        mean, _, wins = paired_difference([(100_000, 20, False)], [(1_000, 1, True)])
        self.assertEqual((mean, wins), (-201_000, 0))

    def test_rival_dnq_count_is_reported_in_twenty_player_game(self):
        game = {'starting_balance': 100000, 'playing_ticks': 2,
                'auction_decision_ms': 500,
                'rules': {'auction_round_duration_ms': 1000}}
        details = {}
        run_episode(load_map(), game, 20261255,
                    [VARIED_CONFIGS[i % len(VARIED_CONFIGS)] for i in range(19)],
                    AdaptiveBot(0), rival_styles=['strong'] * 19, details=details)
        self.assertEqual(details['rival_dnq'], 0)
        self.assertLessEqual(details['rival_dnq'], 19)

    def test_v4_policy_transfer_preserves_existing_predictions(self):
        game_map = load_map()
        sizes = ActionSpaceSizes(num_suppliers=len(game_map.suppliers))
        old = SpiceRushPolicy(sizes)
        old.encoder[0] = nn.Linear(OBS_DIM - 4 * RIVAL_FEATURES, 256)
        source = {'observation_version': 4, 'simulator_version': SIMULATOR_VERSION,
                  'reference_revision': REFERENCE_REVISION,
                  'map_fingerprint': map_fingerprint(game_map),
                  'action_sizes': asdict(sizes), 'policy': old.state_dict()}
        with self.assertRaisesRegex(ValueError, 'Retrain'):
            validate_checkpoint(source)
        migrated = SpiceRushPolicy(sizes)
        transfer_policy(source, migrated, game_map)
        old_obs = torch.randn(3, OBS_DIM - 4 * RIVAL_FEATURES)
        new_obs = torch.cat((old_obs[:, :-7], torch.zeros(3, 4 * RIVAL_FEATURES),
                             old_obs[:, -7:]), dim=1)
        old_out, new_out = old(old_obs), migrated(new_obs)
        for key in old_out.logits:
            self.assertTrue(torch.allclose(old_out.logits[key], new_out.logits[key], atol=1e-5), key)
        self.assertTrue(torch.allclose(old_out.value, new_out.value, atol=1e-5))

    def test_twenty_player_observation_capacity(self):
        game_map = load_map()
        small_obs = encode_observation(playing(), 0)
        rival_block = small_obs[-(MAX_RIVALS * RIVAL_FEATURES + 7):-7]
        self.assertEqual(rival_block[RIVAL_FEATURES:], [0.0] * ((MAX_RIVALS - 1) * RIVAL_FEATURES))
        opponents = [HeuristicBot(i + 1, VARIED_CONFIGS[i % len(VARIED_CONFIGS)])
                     for i in range(19)]
        env = SpiceRushEnv(game_map, opponents)
        self.assertEqual(len(env.reset()), OBS_DIM)
        self.assertEqual(len(encode_observation(env.engine, 19)), OBS_DIM)
        with self.assertRaisesRegex(ValueError, 'at most 19 opponents'):
            SpiceRushEnv(game_map, opponents + [HeuristicBot(20)])

    def test_no_store_is_penalized_at_auction_end(self):
        env = SpiceRushEnv(small_map(), [], playing_ticks=1)
        env.reset()
        total_reward = 0.0
        while env.engine.phase == 'AUCTION':
            _, reward, _, _ = env.step({'auction_store': env.engine.current_auction_store,
                                         'participate': 0, 'bid_bucket': 0})
            total_reward += reward
        self.assertEqual(env.engine.classification(0), 'DNQ')
        self.assertAlmostEqual(total_reward, -NO_STORE_PENALTY)

    def test_supply_observation_and_privacy(self):
        e = playing()
        original = encode_observation(e, 0)
        self.assertEqual(len(original), OBS_DIM)
        prior_public_balance = e.teams[1].balance
        e.sign_contract(1, 1, 0, 10, 20, 5)
        # A queued rival contract is private; hold the public leaderboard
        # balance constant to isolate the private contract state.
        e.teams[1].balance = prior_public_balance
        self.assertEqual(encode_observation(e, 0), original)
        e.sign_contract(0, 0, 0, 10, 20, 5)
        self.assertNotEqual(encode_observation(e, 0), original)

    def test_public_rival_memory_features(self):
        e = playing()
        obs = encode_observation(e, 0)
        rival = obs[-(MAX_RIVALS * RIVAL_FEATURES + 7):][:RIVAL_FEATURES]
        self.assertAlmostEqual(rival[0], 1 / 20)  # one public winning bid
        self.assertAlmostEqual(rival[1], 1 / 100000)
        self.assertAlmostEqual(rival[2], 1 / 100000)
        self.assertAlmostEqual(rival[3], 99999 / 100000)
        self.assertEqual(rival[4:], [0.0, 0.0])
        e.sign_contract(0, 0, 0, 10, 20, 5)
        e.step_tick()
        obs = encode_observation(e, 0)
        self.assertAlmostEqual(obs[-7], 0.1)  # public used capacity, 10 / 100
        self.assertAlmostEqual(obs[-(MAX_RIVALS * RIVAL_FEATURES + 7) + 3], 99999 / 100000)

    def test_expert_bids_for_single_zone_when_no_overlap_remains(self):
        # The small map has only one-zone shops; passing every round would
        # guarantee a DNS/DNQ outcome.
        env = SpiceRushEnv(small_map(), [HeuristicBot(1)])
        env.reset()
        self.assertEqual(expert_action(env.engine)['participate'], 1)

    def test_playing_turn_order_is_not_fixed_to_learner_first(self):
        order = []

        class Rival:
            def act_playing(self, engine):
                order.append('rival')

        env = SpiceRushEnv(small_map(), [Rival()], playing_ticks=12, seed=7)
        env.reset()
        env.engine.step_auction_round({0: 1})
        env.engine.step_auction_round({1: 1})
        from bot.training.env import apply_playing_action

        def learner_action(*args):
            order.append('learner')
            return apply_playing_action(*args)

        pairs = []
        with patch('bot.training.env.apply_playing_action', side_effect=learner_action):
            for _ in range(12):
                order.clear()
                env.step({'playing': [{'price_bucket': 3, 'contract_action': 0}] * 2})
                pairs.append(tuple(order))
        self.assertIn(('learner', 'rival'), pairs)
        self.assertIn(('rival', 'learner'), pairs)

    def test_minimum_bid_and_public_auction(self):
        env = SpiceRushEnv(small_map(), [HeuristicBot(1)])
        env.reset()
        e = env.engine
        sid = e.current_auction_store
        self.assertEqual(bid_from_auction_action(e, 0, 1, 0, sid), 1)
        before = encode_observation(e, 0)
        e.submit_bid(1, e.open_rounds[0].id, 100)
        self.assertEqual(bid_from_auction_action(e, 0, 1, 0, sid), 101)
        self.assertNotEqual(encode_observation(e, 0), before)

    def test_policy_selects_only_open_rounds_and_recomputes_probability(self):
        for strategy in ('SEQUENTIAL', 'ZONE_PARALLEL'):
            env = SpiceRushEnv(small_map(), [], rules=GameRules(auction_strategy=strategy))
            obs = env.reset()
            policy = SpiceRushPolicy(ActionSpaceSizes(num_suppliers=1))
            out = policy(torch.tensor([obs] * 16))
            actions, old = sample_action_batch(out, 'AUCTION')
            valid = {r.store_id for r in env.engine.open_rounds}
            self.assertTrue(all(a['auction_store'] in valid for a in actions))
            new, entropy = log_prob_of(out, torch.ones(16, dtype=torch.bool), actions)
            self.assertTrue(torch.allclose(old, new))
            self.assertTrue(torch.isfinite(entropy).all())

    def test_playing_probability_ignores_empty_slots_and_unused_supply_heads(self):
        obs = torch.tensor([encode_observation(playing(), 0)] * 8)
        policy = SpiceRushPolicy(ActionSpaceSizes(num_suppliers=1))
        out = policy(obs)
        actions, old = sample_action_batch(out, 'PLAYING', obs)
        new, _ = log_prob_of(out, torch.zeros(8, dtype=torch.bool), actions, obs)
        self.assertTrue(torch.allclose(old, new))
        for action in actions:
            action['playing'][1]['price_bucket'] = (action['playing'][1]['price_bucket'] + 1) % 6
            if action['playing'][0]['contract_action'] != 1:
                action['playing'][0]['qty_bucket'] = (action['playing'][0]['qty_bucket'] + 1) % 4
        masked, _ = log_prob_of(out, torch.zeros(8, dtype=torch.bool), actions, obs)
        self.assertTrue(torch.allclose(old, masked))

    def test_episode_repeated_decisions_and_reward_telescope(self):
        for strategy in ('SEQUENTIAL', 'ZONE_PARALLEL'):
            env = SpiceRushEnv(small_map(), [], playing_ticks=20, auction_decision_ms=500,
                              rules=GameRules(auction_strategy=strategy))
            env.reset()
            rewards, steps = 0, 0
            while True:
                sid = env.engine.current_auction_store
                a = {'auction_store': sid or 0, 'participate': 1, 'bid_bucket': 0,
                     'playing': [{'price_bucket': 3, 'contract_action': 0}] * 2}
                obs, reward, done, info = env.step(a)
                rewards += reward
                steps += 1
                self.assertEqual(len(obs), OBS_DIM)
                if done:
                    break
            self.assertEqual(steps, (40 if strategy == 'SEQUENTIAL' else 20) + 20)
            self.assertAlmostEqual(rewards, (info['net_worth'] - 100000) / 1000)
            self.assertIsNone(info['classification'])

    def test_legacy_checkpoint_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Retrain'):
            validate_checkpoint({'policy': {}})

    def test_strong_opponent_pool(self):
        league = League(heuristic_weight=0, self_play_weight=0,
                        random_weight=0, strong_weight=1)
        league.add_snapshot(SpiceRushPolicy(ActionSpaceSizes(num_suppliers=1)))
        opponents = league.sample_opponents(3)
        self.assertTrue(all(isinstance(opp, StrongBot) for opp in opponents))

    def test_twenty_player_league_can_sample_distinct_strong_styles(self):
        for weight, cls in [('adaptive_weight', AdaptiveBot),
                            ('multi_supplier_weight', MultiSupplier)]:
            weights = dict(heuristic_weight=0, self_play_weight=0,
                           random_weight=0, strong_weight=0, **{weight: 1})
            league = League(**weights)
            league.add_snapshot(SpiceRushPolicy(ActionSpaceSizes(num_suppliers=1)))
            self.assertTrue(all(isinstance(opp, cls)
                                for opp in league.sample_opponents(19)))

    def test_rival_styles_finish_with_distinct_outcomes(self):
        game = {'starting_balance': 100000, 'playing_ticks': 50,
                'auction_decision_ms': 500,
                'rules': {'auction_round_duration_ms': 1000}}
        game_map = load_map()
        configs = [VARIED_CONFIGS[i % len(VARIED_CONFIGS)] for i in range(19)]
        scores = []
        for name, style in STYLES.items():
            worth, rank, qualified = run_episode(game_map, game, 20261250,
                                                 configs, style(0))
            self.assertGreater(worth, 0, name)
            self.assertTrue(1 <= rank <= 20, name)
            scores.append(round(worth))
        self.assertGreaterEqual(len(set(scores)), 4)
        # A controller must also work from the last seat in a twenty-player lobby.
        worth, rank, qualified = run_episode(game_map, game, 20261251,
                                             configs, StrongBot(0), learner_seat=19)
        self.assertGreater(worth, 0)
        self.assertTrue(1 <= rank <= 20)

    def test_unsupported_policy_capacity_rejected(self):
        with self.assertRaisesRegex(ValueError, '2 owned stores'):
            validate_training_map(small_map(), GameRules(auction_max_stores_per_team=3))


if __name__ == '__main__':
    unittest.main()
