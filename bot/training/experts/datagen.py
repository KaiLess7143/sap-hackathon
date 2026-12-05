"""Imitation data from teacher rule bots through the v6 interface (train-strategy-experts task 2.1).

    python3 -m bot.training.experts.datagen --teacher multi_supplier --games 40 --out DIR [--workers N] [--seed 0]
        [--records DIR --records-games 20]

Each game has 20 teams: the teacher in 2 random seats (wrapped in InterfaceBot), the rest sampled from
STYLES minus the teacher and minus HELD_OUT_STYLES. Game seeds in EXCLUDED_SEEDS are refused (evaluation seeds).
With --records, the first --records-games games of the teacher also write a game_records JSON (others do not). One shard per worker: `shard_XX.pt` (torch) or `shard_XX.json.gz` (no torch;
`json_to_pt` converts it later).
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import random
import time
from array import array
from multiprocessing import Pool
from pathlib import Path

from .. import game_records
from ..env_v6 import auction_step_ms, collect_auction_requests, submit_shuffled
from ..interface import (HEADS, MAX_SLOTS, InterfaceBot, auction_masks, bid_mask, encode, playing_masks)
from ..simulator.engine import AUCTION, PLAYING, Engine
from ..simulator.map_loader import load_map
from ..simulator.rival_styles import STYLES
from ..simulator.rules import GameRules

TEACHER_SEATS, TEAMS = 2, 20
HELD_OUT_STYLES = frozenset({"style_switcher", "zone_portfolio", "fast_adaptive"})  # evaluation-only rivals
EXCLUDED_SEEDS = (range(5000, 5050), range(10000, 10050))  # evaluation seeds, never used for data


def check_seeds(seeds) -> None:
    bad = sorted(s for s in seeds if any(s in r for r in EXCLUDED_SEEDS))
    if bad:
        raise ValueError(f"game seeds {bad[:5]} are in the excluded evaluation ranges 5000:5050 / 10000:10050")


def rival_pool(teacher: str) -> list[str]:
    return [s for s in STYLES if s != teacher and s not in HELD_OUT_STYLES]
PHASE_ID = {AUCTION: 0, PLAYING: 1}


class Recorder:
    """Collects one record per teacher decision (flat as float32 bytes to keep memory small)."""

    def __init__(self, seed: int, game: int):
        self.seed, self.game, self.rows = seed, game, []
        self.bots: dict[int, InterfaceBot] = {}

    def __call__(self, kind: str, engine: Engine, team_id: int, action: dict) -> None:
        if kind == "auction":
            masks = {**auction_masks(engine, team_id), "bid": bid_mask(engine, team_id, action["store"])}
            slot = [0.0] * MAX_SLOTS
        else:
            masks = playing_masks(engine, team_id, action["store"])
            slot = [float(i == sorted(engine.teams[team_id].owned_stores).index(action["store"])) for i in range(MAX_SLOTS)]
        self.rows.append({"flat": array("f", encode(engine, team_id).flat).tobytes(), "slot": slot,
                          "phase": PHASE_ID[engine.phase], "masks": masks, "action": action,
                          "error": self.bots[team_id].errors[-1], "seed": self.seed, "game": self.game,
                          "seat": team_id})


def play_game(teacher: str, seed: int, game: int, game_map=None, ticks: int = 50, records_dir=None) -> list[dict]:
    check_seeds([seed])
    rng = random.Random(seed)
    others = rival_pool(teacher)
    seats = rng.sample(range(TEAMS), TEACHER_SEATS)
    rec = Recorder(seed, game)
    bots, specs = [], []
    for t in range(TEAMS):
        if t in seats:
            bots.append(InterfaceBot(STYLES[teacher](t), on_record=rec))
            rec.bots[t] = bots[-1]
            specs.append(f"rule:{teacher}")
        else:
            name = rng.choice(others)
            bots.append(STYLES[name](t))
            specs.append(f"rule:{name}")
    gr = game_records.make(records_dir, f"{teacher}_s{seed}", specs, seed, f"datagen:{teacher}")
    e = Engine(game_map or load_map(), list(range(TEAMS)), starting_balance=100_000, playing_ticks=ticks,
               rng=random.Random(seed), rules=GameRules(auction_round_duration_ms=10_000))
    while e.phase == AUCTION:
        submit_shuffled(e, collect_auction_requests(e, bots))
        e.advance_auction(auction_step_ms(e))
    while e.phase == PLAYING:
        order = list(bots)
        e.rng.shuffle(order)
        for b in order:
            b.act_playing(e)
        if gr:
            gr.pre_tick(e)
        e.step_tick()
        if gr:
            gr.post_tick(e)
    if gr:
        gr.finish(e)
    return rec.rows


def pack(rows: list[dict], teacher: str) -> dict:
    """Column form: flat bytes stay bytes until `to_torch`/`to_json`."""
    n = len(rows)
    masks = {h: [[False] * HEADS[h] for _ in range(n)] for h in HEADS}
    actions = {h: [-1] * n for h in HEADS}
    for i, r in enumerate(rows):
        for h, m in r["masks"].items():
            masks[h][i] = list(m)
        for h, v in r["action"].items():
            if r["phase"] == 0 or h != "store":  # playing "store" is the slot's store id, kept apart
                actions[h][i] = v
    for i, r in enumerate(rows):
        if r["phase"] == 0 and r["action"]["bid"] == 0:
            actions["store"][i] = -1  # a pass has no target: the store head is ignored in the loss
    return {"teacher": teacher, "flat": b"".join(r["flat"] for r in rows), "slot": [r["slot"] for r in rows],
            "phase": [r["phase"] for r in rows], "masks": masks, "actions": actions,
            "error": [r["error"] for r in rows], "seed": [r["seed"] for r in rows],
            "game": [r["game"] for r in rows], "seat": [r["seat"] for r in rows],
            "store_id": [r["action"].get("store", -1) if r["phase"] == 1 else -1 for r in rows]}


def to_torch(d: dict) -> dict:
    import torch
    n = len(d["phase"])
    flat = torch.frombuffer(bytearray(d["flat"]), dtype=torch.float32).reshape(n, -1) if n else torch.zeros(0, 0)
    return {"teacher": d["teacher"], "flat": flat, "slot": torch.tensor(d["slot"], dtype=torch.float32).reshape(n, MAX_SLOTS),
            "phase": torch.tensor(d["phase"], dtype=torch.uint8),
            "masks": {h: torch.tensor(m, dtype=torch.bool).reshape(n, HEADS[h]) for h, m in d["masks"].items()},
            "actions": {h: torch.tensor(a, dtype=torch.int64) for h, a in d["actions"].items()},
            "error": torch.tensor(d["error"], dtype=torch.float32), "seed": torch.tensor(d["seed"], dtype=torch.int64),
            "game": torch.tensor(d["game"], dtype=torch.int64), "seat": torch.tensor(d["seat"], dtype=torch.int64),
            "store_id": torch.tensor(d["store_id"], dtype=torch.int64)}


def to_json_ready(d: dict) -> dict:
    n = len(d["phase"])
    flat = array("f")
    flat.frombytes(d["flat"])
    dim = len(flat) // n if n else 0
    return {**d, "flat": [flat[i * dim:(i + 1) * dim].tolist() for i in range(n)]}


def json_to_pt(path, out=None):
    """Converts a `.json.gz` shard written without torch to the `.pt` layout."""
    import torch
    with gzip.open(path, "rt") as f:
        d = json.load(f)
    flat = array("f", [x for row in d["flat"] for x in row]).tobytes()
    out = out or str(path).replace(".json.gz", ".pt")
    torch.save(to_torch({**d, "flat": flat}), out)
    return out


def save_shard(d: dict, base: Path) -> Path:
    try:
        import torch
        torch.save(to_torch(d), str(base) + ".pt")
        return Path(str(base) + ".pt")
    except (ImportError, OSError, ValueError):  # torch missing or its libraries unusable
        path = Path(str(base) + ".json.gz")
        with gzip.open(path, "wt") as f:
            json.dump(to_json_ready(d), f)
        return path


def _worker(args):
    teacher, games, base_seed, out, k, ticks, records, records_games = args
    rows = []
    for g in games:
        rows += play_game(teacher, base_seed + g, g, ticks=ticks[g % len(ticks)], records_dir=records if g < records_games else None)
    path = save_shard(pack(rows, teacher), Path(out) / f"shard_{k:02d}")
    return str(path), len(rows), len(games)


def generate(teacher: str, games: int, out, workers: int | None = None, seed: int = 0, ticks: int = 50,
             records=None, records_games: int = 20) -> list[tuple]:
    if teacher not in STYLES:
        raise SystemExit(f"unknown teacher {teacher!r}; choose from {sorted(STYLES)}")
    check_seeds(range(seed, seed + games))
    ticks = tuple(int(t) for t in str(ticks).split(","))  # horizons cycle over the games, e.g. "200,500,1000"
    workers = workers or os.cpu_count() or 1
    Path(out).mkdir(parents=True, exist_ok=True)
    workers = max(1, min(workers, games))
    chunks = [list(range(k, games, workers)) for k in range(workers)]
    jobs = [(teacher, c, seed, str(out), k, ticks, records and str(records), records_games) for k, c in enumerate(chunks)]
    with Pool(workers) as pool:
        return pool.map(_worker, jobs)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--teacher", required=True)
    ap.add_argument("--games", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--ticks", default="50", help="playing ticks, or a comma list cycled over games (mixed horizons)")
    ap.add_argument("--records", default=None, help="dir for game_records JSON of the first --records-games games")
    ap.add_argument("--records-games", type=int, default=20)
    a = ap.parse_args()
    t0 = time.time()
    results = generate(a.teacher, a.games, a.out, a.workers, a.seed, a.ticks, a.records, a.records_games)
    dt = time.time() - t0
    records = sum(r[1] for r in results)
    print(f"{a.games} games, {records} records, {dt:.1f}s, {a.games / dt:.2f} games/s, "
          f"{records / a.games:.0f} records/game; shards: {[r[0] for r in results]}")


if __name__ == "__main__":
    main()
