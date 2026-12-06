#!/usr/bin/env python3
"""Queue one bot for the next published game without overlapping the current bot.

The current process supplies its already-authorized API key through /proc.
The key stays in this process's memory and then in the replacement process's
environment; it is never printed or written to disk.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bot.training.live import Client


def key_from_process(pid: int, team: str) -> str:
    process = Path(f'/proc/{pid}')
    args = (process / 'cmdline').read_bytes().decode().split('\0')
    if 'bot.training.play_live' not in args or '--team' not in args:
        raise RuntimeError('Source PID is not the expected live bot')
    if args[args.index('--team') + 1] != team:
        raise RuntimeError('Source bot team differs from handoff team')
    parts = (process / 'environ').read_bytes().split(b'\0')
    token = next((part.split(b'=', 1)[1].decode() for part in parts
                  if part.startswith(b'SPICERUSH_API_KEY=')), '')
    if not token:
        raise RuntimeError('Source process has no API key')
    return token


def finished_summary(path: Path) -> bool:
    if not path.is_file():
        return False
    return '- outcome: finished' in path.read_text(encoding='utf-8')


def wait_old_game(pid: int, summary: Path):
    print(f'Waiting for current bot PID {pid} to finish', flush=True)
    while Path(f'/proc/{pid}').exists():
        time.sleep(2)
    if not finished_summary(summary):
        raise RuntimeError('Current bot exited without a finished game summary; handoff paused')
    print('Current game finished and old client exited', flush=True)


def wait_next_lobby(client: Client):
    shown = None
    while True:
        try:
            status, state = client.request('GET', '/game/state')
        except OSError:
            status, state = 0, {}
        phase = state.get('phase') if status == 200 and isinstance(state, dict) else None
        if status in (401, 403):
            raise RuntimeError('Server rejected handoff authentication')
        if phase in ('LOBBY', 'AUCTION'):
            print(f'Next game ready; phase={phase}', flush=True)
            return
        if phase == 'PLAYING':
            raise RuntimeError('Next game reached PLAYING before handoff; automatic launch paused')
        label = f'HTTP {status}, phase={phase}'
        if label != shown:
            print(f'Waiting for next lobby: {label}', flush=True)
            shown = label
        time.sleep(300 if status == 429 else 3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--old-pid', type=int, required=True)
    parser.add_argument('--old-summary', type=Path, required=True)
    parser.add_argument('--new-root', type=Path, required=True)
    parser.add_argument('--server', required=True)
    parser.add_argument('--team', required=True)
    parser.add_argument('--ticks', type=int, required=True)
    args = parser.parse_args()
    token = key_from_process(args.old_pid, args.team)
    launcher = (args.new_root / 'scripts/final_round.sh').resolve()
    if not launcher.is_file() or args.ticks <= 0:
        raise RuntimeError('New release or tick count is invalid')
    wait_old_game(args.old_pid, args.old_summary)
    wait_next_lobby(Client(args.server, api_key=token))
    env = os.environ.copy()
    env.update(SPICERUSH_API_KEY=token, SERVER=args.server, EXPECTED_TEAM=args.team)
    env.pop('SPICERUSH_RESUME_CURRENT', None)
    os.chdir(args.new_root)
    print(f'Launching next primary bot from {args.new_root}', flush=True)
    os.execvpe('bash', ['bash', str(launcher), 'primary', str(args.ticks)], env)


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, ValueError) as error:
        raise SystemExit(f'Next-game handoff stopped: {type(error).__name__}') from None
