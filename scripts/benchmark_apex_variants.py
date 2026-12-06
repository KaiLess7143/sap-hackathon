"""Evaluate one Apex challenger in paired 500-tick games against recorded-team profiles."""
import argparse
import importlib
import json
import random
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELD = ROOT / 'openspec/changes/catalog-strategies/real-field'
sys.path[:0] = [str(ROOT), str(FIELD / 'clones'), str(FIELD)]
from clones import Clone, NAMES, TEAMS, new_engine
from bot.training.simulator.apex_bot import ApexBot
from bot.training.simulator.engine import AUCTION, PLAYING

MAPS = json.loads((FIELD / 'real_maps.json').read_text())
TOP = sorted(NAMES, key=lambda n: -TEAMS[n]['net_worth'])[:8]


def run(seed, scenario, challenger, map_idx):
    rng = random.Random(seed)
    engine = new_engine(MAPS[map_idx], seed, ticks=500, teams=20)
    seat = rng.randrange(20)
    opponents = rng.sample(NAMES, 19) if scenario == 'mixed' else [TOP[i % len(TOP)] for i in range(19)]
    rng.shuffle(opponents)
    opponents.insert(seat, None)
    bots = [Clone(i, name, seed) if name else challenger(i) for i, name in enumerate(opponents)]
    focal = bots[seat]
    focal.configure_open_bidding(no_snipe=True)
    while engine.phase == AUCTION:
        requests = []
        for b in bots:
            if b is focal and not b.auction_due(engine):
                continue
            sid, bid = b.decide_auction(engine)
            if bid is not None:
                auction = engine.round_for_store(sid)
                if auction:
                    requests.append((b.team_id, auction.id, bid))
        engine.rng.shuffle(requests)
        for action in requests:
            engine.submit_bid(*action)
        engine.advance_auction(100)
    team = engine.teams[seat]
    result = {'seat': seat, 'map_index': map_idx, 'field': scenario, 'seed': seed,
              'stores': sorted(team.owned_stores), 'post_auction_cash': team.balance}
    while engine.phase == PLAYING:
        order = list(bots)
        engine.rng.shuffle(order)
        for bot in order:
            bot.act_playing(engine)
        engine.step_tick()
    score = engine.net_worth(seat)
    qualified = engine.classification(seat) is None
    rank = 1 + sum(engine.net_worth(i) > score and engine.classification(i) is None for i in range(20)) if qualified else None
    return dict(result, net_worth=score, rank=rank, qualified=qualified, top7=qualified and rank <= 7, cash=team.balance)


def pair(job):
    seed, field, module, cls, map_idx = job
    challenger = getattr(importlib.import_module(module), cls)
    base, trial = [run(seed, field, bot, map_idx) for bot in (ApexBot, challenger)]
    assert (base['stores'], base['post_auction_cash']) == (trial['stores'], trial['post_auction_cash'])
    return {'base': base, 'trial': trial, 'delta': trial['net_worth'] - base['net_worth']}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate', required=True); p.add_argument('--start', type=int, required=True)
    p.add_argument('--pairs', type=int, required=True); p.add_argument('--out', type=Path, required=True)
    p.add_argument('--workers', type=int, default=3)
    args = p.parse_args(); module, cls = args.candidate.split(':')
    jobs = [(args.start + i, ('mixed', 'top8')[i % 2], module, cls, (i // 2) % len(MAPS)) for i in range(args.pairs)]
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(pair, jobs))
    diffs = [r['delta'] for r in rows]
    summary = {'pairs': len(rows), 'mean_delta': statistics.mean(diffs), 'median_delta': statistics.median(diffs),
               'improved': sum(d > 0 for d in diffs), 'worse': sum(d < 0 for d in diffs)}
    for key in ('base', 'trial'):
        summary[key] = {m: sum(r[key][m] for r in rows) for m in ['top7', 'qualified']}
        summary[key]['mean_nw'] = statistics.mean(r[key]['net_worth'] for r in rows)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({'candidate': args.candidate, 'summary': summary, 'pairs': rows}, indent=2)+'\n')
    print(json.dumps(summary))

if __name__ == '__main__': main()
