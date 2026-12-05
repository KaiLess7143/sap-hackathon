"""The bot to use for a given game length, from best/ticks_NNN.json (see tune_ticks.py).

    bot = make_bot(playing_ticks, team_id)   # has decide_auction(engine) and act_playing(engine)

The length closest in ratio to a trained one wins, so 150 ticks uses the 100-tick model.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from bot.training.simulator.rival_styles import STYLES

BEST = Path(__file__).parent / "best"


def model_for(playing_ticks: int, path: Path = BEST) -> dict:
    trained = {int(f.stem.split("_")[1]): f for f in path.glob("ticks_*.json")}
    if not trained:
        raise FileNotFoundError(f"no trained models in {path}")
    ticks = min(trained, key=lambda t: abs(math.log(max(1, playing_ticks) / t)))
    return {"trained_ticks": ticks, **json.loads(trained[ticks].read_text())}


def make_bot(playing_ticks: int, team_id: int, path: Path = BEST):
    model = model_for(playing_ticks, path)
    bot = STYLES[model["bot"]](team_id)
    bot.cfg.update(model["settings"])
    return bot
