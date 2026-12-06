import importlib.util
import os
from pathlib import Path
import queue
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from bot.training.live_params import apply_live_params

ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location('standby', ROOT / 'scripts/final_apex_standby.py')
standby = importlib.util.module_from_spec(spec)
spec.loader.exec_module(standby)


class StandbyTests(unittest.TestCase):
    def test_winner_keeps_snipe_timing(self):
        args = SimpleNamespace(bot='winner', ticks=500, expected_team='UPBeee')
        self.assertNotIn('--no-snipe', standby.game_command(args, 'https://example.test'))
        args.bot = 'apex'
        self.assertIn('--no-snipe', standby.game_command(args, 'https://example.test'))

    def test_frozen_fallback_ignores_mutable_parameters(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'apex.json'
            path.write_text('{"bot":"rule:apex","parameters":{"first_max":0.85}}')
            bot = SimpleNamespace(cfg={'first_max': 0.70})
            logs = Mock()
            logs.dir = directory
            with patch.dict(os.environ, {'SPICERUSH_FINAL_LOCKED_PARAMS': '1'}):
                result = apply_live_params(bot, 'rule:apex', str(path), logs)
            self.assertEqual(bot.cfg['first_max'], 0.70)
            self.assertEqual(result['overrides'], {})

    def test_explicit_server_required(self):
        env = dict(os.environ)
        env.pop('SERVER', None)
        result = subprocess.run(['bash', str(ROOT/'scripts/play_final_apex.sh'), 'apex', '500'], env=env, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'SERVER', result.stderr)
        for url in ('', 'http://example.test', 'https://key@example.test', 'https://example.test?key=secret'):
            with self.assertRaises(ValueError):
                standby.normalize_server(url)

    def test_identity_mismatch(self):
        client = Mock()
        client.request.return_value = (200, {'teamName': 'wrong'})
        with self.assertRaises(RuntimeError):
            standby.verify_identity(client, 'Rival Leader')
        client.request.assert_called_once_with('GET', '/teams/me')

    def test_phase_gate_and_immediate_sse(self):
        self.assertFalse(standby.auction_event('tick', {'phase': 'PLAYING'}))
        self.assertFalse(standby.auction_event('auction', {'status': 'CLOSED'}))
        client = Mock()
        client.request.return_value = (200, {'phase': 'LOBBY'})
        client.stream.side_effect = lambda events, stop: events.put(('auction', {'status': 'OPEN'}))
        standby.wait_for_auction(client)
        client.request.assert_called_once_with('GET', '/game/state')

    def test_resume_current_game_joins_playing_but_rejects_finished(self):
        client = Mock()
        client.request.return_value = (200, {'phase': 'PLAYING'})
        standby.resume_current_game(client)
        client.request.assert_called_once_with('GET', '/game/state')
        client.request.return_value = (200, {'phase': 'FINISHED'})
        with self.assertRaises(RuntimeError):
            standby.resume_current_game(client)

    def test_singleton_scoped_server_team(self):
        with tempfile.TemporaryDirectory() as directory:
            first = standby.acquire_lock('https://a.test', 'team', directory)
            with self.assertRaises(RuntimeError):
                standby.acquire_lock('https://a.test', 'team', directory)
            other = standby.acquire_lock('https://b.test', 'team', directory)
            first.close()
            replacement = standby.acquire_lock('https://a.test', 'team', directory)
            other.close()
            replacement.close()

    def test_legacy_client_scoped_server_and_key(self):
        with tempfile.TemporaryDirectory() as directory:
            process = Path(directory)/'123'
            process.mkdir()
            (process/'cmdline').write_bytes(b'python\0wait_game.py\0https://practice.test\0')
            (process/'environ').write_bytes(b'SPICERUSH_API_KEY=secret\0')
            self.assertEqual(standby.existing_client('https://practice.test', 'secret', Path(directory)), 123)
            self.assertIsNone(standby.existing_client('https://final.test', 'secret', Path(directory)))
            self.assertIsNone(standby.existing_client('https://practice.test', 'other', Path(directory)))

    def test_missing_proc_uses_final_launcher_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertIsNone(standby.existing_client('https://final.test', 'secret', Path(directory) / 'proc'))
            lock = standby.acquire_lock('https://final.test', 'team', directory)
            with self.assertRaises(RuntimeError):
                standby.acquire_lock('https://final.test', 'team', directory)
            lock.close()
