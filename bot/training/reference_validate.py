"""Differential economic traces against compiled upstream Java services.

Usage: python -m bot.training.reference_validate --upstream ../SpiceRush
Requires Maven and JDK 25+. No server credentials or networked game is modified.
Repository doubles replace persistence only; economic services are upstream code.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile

from .simulator.engine import Engine, PLAYING
from .simulator.map_loader import GameMap, Store, Supplier, Zone
from .simulator.rules import GameRules, REFERENCE_REVISION


def cases(count=24):
    for seed in range(count):
        rng = random.Random(seed)
        n = 3
        stores = [dict(capacity=rng.choice([7, 40, 100, 500]), owner=i % 2,
                       stock=rng.randrange(7), price=rng.choice([0, 10, 20, 40, 60, 100]),
                       rating=rng.choice([0.5, 3.0, 5.0])) for i in range(n)]
        zones = [dict(population=rng.choice([3, 7, 200, 450]), stores=[0, 1]),
                 dict(population=rng.choice([3, 21, 100]), stores=[0, 2])]
        suppliers = [dict(price=20, capacity=40), dict(price=23, capacity=25)]
        rules = dict(max_contract_duration_fraction=0.25, contract_cancel_penalty_percent=rng.choice([0, 20, 33, 100]),
                     max_live_contracts_per_team=4, max_contracts_per_team=12,
                     demand_per_customer=rng.choice([0.5, 1.5, 2.0]))
        actions = []
        for tick in range(20):
            commands = []
            if tick % 3 == 0:
                for sid in range(n):
                    supplier = rng.randrange(2)
                    commands.append(dict(kind='sign', team=sid % 2, store=sid, supplier=supplier,
                                         qty=rng.choice([1, 10, 25]), price=suppliers[supplier]['price'] + rng.randrange(3),
                                         duration=rng.choice([1, 2, 4, 5, 6])))
            if tick % 4 == 0:
                commands.append(dict(kind='price', store=rng.randrange(n), price=rng.choice([10, 20, 31, 40, 100])))
            if tick in (2, 7, 18):
                commands.append(dict(kind='cancel', team=rng.randrange(2), contract=1))
            actions.append(commands)
        yield dict(balances=[100000, 100000], stores=stores, zones=zones, suppliers=suppliers,
                   playing_ticks=20, rules=rules, actions=actions)


def python_trace(case):
    stores = [Store(i, f'store{i}', s['capacity']) for i, s in enumerate(case['stores'])]
    zones = []
    for i, z in enumerate(case['zones']):
        zones.append(Zone(i, f'zone{i}', z['population'], z['stores']))
        for sid in z['stores']:
            stores[sid].zone_ids.append(i)
    suppliers = [Supplier(i, f'supplier{i}', s['price'], s['capacity']) for i, s in enumerate(case['suppliers'])]
    e = Engine(GameMap(zones, stores, suppliers), list(range(len(case['balances']))),
               playing_ticks=case['playing_ticks'], rules=GameRules(**case['rules']))
    e.phase = PLAYING
    for sid, s in enumerate(case['stores']):
        e.store_owner[sid] = s['owner']
        if s['owner'] >= 0:
            e.teams[s['owner']].owned_stores.add(sid)
        e.store_stock[sid], e.store_price[sid], e.store_rating[sid] = s['stock'], s['price'], s['rating']
    for i, balance in enumerate(case['balances']):
        e.teams[i].balance = balance
    trace = []
    for actions in case['actions']:
        outcomes = []
        for a in actions:
            if a['kind'] == 'price':
                outcomes.append(e.set_price(e.store_owner[a['store']], a['store'], a['price']))
            elif a['kind'] == 'sign':
                outcomes.append(e.sign_contract(a['team'], a['store'], a['supplier'], a['qty'], a['price'], a['duration']))
            else:
                outcomes.append(e.cancel_contract(a['team'], a['contract']))
        e.step_tick()
        contracts = sorted((c for team in e.teams.values() for c in team.contracts.values()), key=lambda c: c.id)
        trace.append(dict(outcomes=outcomes, balance=[t.balance for t in e.teams.values()], stock=e.store_stock.copy(),
                          rating=e.store_rating.copy(), capacity=e.supplier_used_capacity.copy(),
                          net_worth=[e.net_worth(t) for t in e.teams],
                          contracts=[[c.id, c.status, c.start_tick, c.end_tick] for c in contracts]))
    return trace


def auction_cases():
    def bid(team, round_id, amount):
        return dict(kind='bid', team=team, round=round_id, amount=amount)
    def advance(ms):
        return dict(kind='advance', ms=ms)
    yield dict(auction=True, strategy='SEQUENTIAL', max_stores=2, balance=100,
               actions=[bid(0, 1, 10), bid(1, 1, 10), bid(1, 1, 11), advance(500),
                        bid(1, 1, 11), bid(0, 1, 12), advance(500), bid(0, 1, 13),
                        advance(9000), bid(1, 2, 1), advance(10000)])
    yield dict(auction=True, strategy='ZONE_PARALLEL', max_stores=2, balance=100,
               actions=[bid(1, 2, 40), bid(0, 1, 70), advance(500), bid(0, 2, 60), advance(9500)])
    yield dict(auction=True, strategy='ZONE_PARALLEL', max_stores=1, balance=100,
               actions=[bid(1, 1, 30), bid(0, 2, 50), advance(500), bid(0, 1, 50), advance(9500)])
    yield dict(auction=True, strategy='SEQUENTIAL', max_stores=2, balance=100,
               actions=[advance(9900), bid(0, 1, 1), advance(100), bid(0, 2, 1), advance(400),
                        bid(0, 2, 1), bid(1, 2, 200), advance(9600)])


def python_auction(case):
    m = GameMap([Zone(0, 'zone', 10, [0, 1])], [Store(i, str(i), 100, [0]) for i in range(2)],
                [Supplier(0, 'supplier', 20, 100)])
    rules = GameRules(auction_strategy=case['strategy'], auction_max_stores_per_team=case['max_stores'])
    e = Engine(m, [0, 1], starting_balance=case['balance'], rules=rules,
               auction_order=[0, 1] if case['strategy'] == 'SEQUENTIAL' else None)
    outcomes = []
    for action in case['actions']:
        if action['kind'] == 'bid':
            accepted = e.submit_bid(action['team'], action['round'], action['amount'])
            outcomes.append('ACCEPTED' if accepted else e.last_bid_error)
        else:
            e.advance_auction(action['ms'])
    return dict(outcomes=outcomes, balance=[t.balance for t in e.teams.values()],
                rounds=[[r.status, r.winner[0] if r.winner else None,
                         r.winner[1] if r.winner else None, r.win_outcome] for r in e.auction_rounds.values()])


def compare(actual, expected, path=''):
    if isinstance(expected, dict):
        if actual.keys() != expected.keys():
            raise AssertionError(f'{path}: keys differ')
        for key in expected:
            compare(actual[key], expected[key], f'{path}.{key}')
    elif isinstance(expected, list):
        if len(actual) != len(expected):
            raise AssertionError(f'{path}: lengths {len(actual)} != {len(expected)}')
        for i, (a, b) in enumerate(zip(actual, expected)):
            compare(a, b, f'{path}[{i}]')
    elif isinstance(expected, float):
        if abs(actual - expected) > 1e-10:
            raise AssertionError(f'{path}: Python {actual!r} != Java {expected!r}')
    elif actual != expected:
        raise AssertionError(f'{path}: Python {actual!r} != Java {expected!r}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upstream', type=Path, default=Path('../SpiceRush'))
    parser.add_argument('--mvn', default='mvn')
    parser.add_argument('--cases', type=int, default=24)
    args = parser.parse_args()
    root = args.upstream.resolve()
    revision = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
    if revision != REFERENCE_REVISION:
        raise SystemExit(f'Expected reference {REFERENCE_REVISION}, found {revision}; use a separate pinned checkout')
    if subprocess.check_output(['git', '-C', str(root), 'diff', 'HEAD', '--', 'game-server/src/main'], text=True):
        raise SystemExit('Reference Java source is modified; use a clean checkout')
    with tempfile.TemporaryDirectory(prefix='spicerush-parity-') as tmp:
        cp_file = Path(tmp) / 'classpath'
        subprocess.run([args.mvn, '-q', '-f', str(root / 'game-server/pom.xml'), '-DskipTests', 'compile',
                        'dependency:build-classpath', f'-Dmdep.outputFile={cp_file}'], check=True)
        cp = os.pathsep.join([str(root / 'game-server/target/classes'), cp_file.read_text().strip()])
        source = Path(__file__).parent / 'reference/ReferenceOracle.java'
        subprocess.run(['javac', '-cp', cp, '-d', tmp, str(source)], check=True)
        # Use the subclass mock maker: repository doubles need no JVM agent attach.
        extension = Path(tmp) / 'mockito-extensions/org.mockito.plugins.MockMaker'
        extension.parent.mkdir()
        extension.write_text('mock-maker-subclass\n')
        scenarios = list(cases(args.cases)) + list(auction_cases())
        result = subprocess.run(['java', '-cp', tmp + os.pathsep + cp,
                                 'com.hackathon.retail.service.ReferenceOracle'],
                                input=''.join(json.dumps(case) + '\n' for case in scenarios),
                                text=True, capture_output=True, check=True)
        reference = [json.loads(line[len('PARITY:'):]) for line in result.stdout.splitlines() if line.startswith('PARITY:')]
        if len(reference) != len(scenarios):
            raise AssertionError(f'Expected {len(scenarios)} Java traces; got {len(reference)}')
        for i, (case, expected) in enumerate(zip(scenarios, reference)):
            compare(python_auction(case) if case.get("auction") else python_trace(case), expected, f'case[{i}]')
        print(f'PASS: {args.cases} economic traces / {sum(len(x) for x in reference[:args.cases])} ticks + 4 auction traces; reference {revision}')
        print('Compared economic action outcomes, cash, inventory, ratings, supplier capacity, contract lifecycle, net worth; auction cooldown/rejections, winning bids and fallback.')
        print('Service-level check with repository doubles; HTTP/SSE/database concurrency not covered.')


if __name__ == '__main__':
    main()
