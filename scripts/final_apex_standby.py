#!/usr/bin/env python3
"""Verify the final account and enter the game when its auction opens."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import queue
import sys
import tempfile
import threading
import time
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bot.training.live import Client


def normalize_server(server):
    url = urlsplit(server)
    if url.scheme != 'https' or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError('SERVER must be an explicit HTTPS URL without credentials, query, or fragment')
    return server.rstrip('/')


def acquire_lock(server, team, directory=None):
    digest = hashlib.sha256(f'{server}|{team}'.encode()).hexdigest()[:24]
    path = Path(directory or tempfile.gettempdir()) / f'spicerush-final-{digest}.lock'
    handle = path.open('a')
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        raise RuntimeError('A client already holds the lock for this server and team') from None
    os.set_inheritable(handle.fileno(), True)
    return handle


def existing_client(server, token, proc=Path('/proc')):
    """Find legacy launchers for this account without printing their environment."""
    # macOS has no /proc; the per-account file lock still prevents duplicate
    # final launchers on that host.
    if not proc.is_dir():
        return None
    for directory in proc.iterdir():
        if not directory.name.isdigit() or int(directory.name) == os.getpid():
            continue
        try:
            args = (directory / 'cmdline').read_bytes().decode().split('\0')
            recognized = any(value.endswith(('play_single_apex.sh', 'wait_game.py', 'play_server.sh'))
                             or value == 'bot.training.play_live' for value in args)
            if not recognized:
                continue
            environment = dict(item.split('=', 1) for item in (directory / 'environ').read_bytes().decode().split('\0') if '=' in item)
            if environment.get('SPICERUSH_API_KEY') != token:
                continue
            urls = [value.rstrip('/') for value in args if value.startswith('https://')]
            if '--server' in args:
                urls.append(args[args.index('--server') + 1].rstrip('/'))
            if environment.get('SERVER'):
                urls.append(environment['SERVER'].rstrip('/'))
            if not urls and any(value.endswith(('play_single_apex.sh', 'play_server.sh')) for value in args):
                urls.append('https://sap-hackathon-2026.durlea.com')
            if server in urls:
                return int(directory.name)
        except (OSError, UnicodeError, IndexError, ValueError):
            continue
    return None


def verify_identity(client, expected):
    status, me = client.request('GET', '/teams/me')
    while status == 429:
        print('Authentication rate limited; waiting 300 seconds before retry', flush=True)
        time.sleep(300)
        status, me = client.request('GET', '/teams/me')
    if status != 200 or not isinstance(me, dict) or me.get('teamName') != expected:
        raise RuntimeError('Account identity verification failed')


def auction_event(name, data):
    if not isinstance(data, dict):
        return False
    return (name == 'auction' and data.get('status') == 'OPEN') or (name == 'tick' and data.get('phase') == 'AUCTION')


def wait_for_auction(client):
    events, stop = queue.Queue(), threading.Event()
    threading.Thread(target=client.stream, args=(events, stop), daemon=True).start()
    next_poll, shown = 0.0, None
    try:
        while True:
            now = time.monotonic()
            if now >= next_poll:
                try:
                    status, state = client.request('GET', '/game/state')
                except OSError:
                    status, state = 0, {}
                if status in (401, 403):
                    raise RuntimeError('Server rejected authentication while waiting')
                phase = state.get('phase') if status == 200 and isinstance(state, dict) else 'RECONNECTING'
                if phase == 'AUCTION':
                    return
                if phase != shown:
                    print(f'Waiting for auction; phase={phase}', flush=True)
                    shown = phase
                next_poll = time.monotonic() + (300 if status == 429 else 5)
            try:
                name, data = events.get(timeout=max(0.01, next_poll - time.monotonic()))
            except queue.Empty:
                continue
            if auction_event(name, data):
                return
    finally:
        stop.set()


def resume_current_game(client):
    status, state = client.request('GET', '/game/state')
    if status != 200 or not isinstance(state, dict):
        raise RuntimeError('Could not inspect current game for failover')
    phase = state.get('phase')
    if phase == 'FINISHED':
        raise RuntimeError('Current game is already finished; use the normal next-round launch')
    if phase in ('AUCTION', 'PLAYING'):
        print(f'Resuming current game; phase={phase}', flush=True)
        return
    wait_for_auction(client)


def game_command(args, server):
    command = [sys.executable, '-u', '-m', 'bot.training.play_live', '--bot', f'rule:{args.bot}',
               '--server', server, '--playing-ticks', str(args.ticks), '--team', args.expected_team]
    # Winner's tested Durlea source uses timing="snipe". --no-snipe would
    # override that setting in configure_open_bidding.
    if args.bot != 'winner':
        command.append('--no-snipe')
    return command


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bot', required=True)
    parser.add_argument('--ticks', required=True, type=int)
    parser.add_argument('--server', required=True)
    parser.add_argument('--expected-team', required=True)
    parser.add_argument('--resume-current', action='store_true', help='join an active auction or game after a host failure')
    args = parser.parse_args()
    server = normalize_server(args.server)
    if args.ticks <= 0:
        parser.error('--ticks must be positive')
    token = os.environ.get('SPICERUSH_API_KEY')
    if not token:
        parser.error('SPICERUSH_API_KEY is required')
    lock = acquire_lock(server, args.expected_team)
    duplicate = existing_client(server, token)
    if duplicate:
        raise SystemExit(f'Existing client for this server/account has PID {duplicate}')
    client = Client(server, api_key=token)
    verify_identity(client, args.expected_team)
    print(f'Identity verified for {args.expected_team}', flush=True)
    if args.resume_current:
        resume_current_game(client)
    else:
        wait_for_auction(client)
    # exec closes the standby SSE and replaces all its threads. The account lock
    # stays inherited by the single game process.
    command = game_command(args, server)
    os.chdir(ROOT)
    os.execvpe(sys.executable, command, os.environ.copy())
    lock.close()


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError) as error:
        raise SystemExit(f'Final launcher stopped: {type(error).__name__}') from None
