"""Reads a recorded game folder (db/*.csv + game.json) and replays it through our simulator.

    python -I gamedump.py FOLDER      # how close is our engine to the real server?"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))
from bot.training.simulator.engine import PLAYING, Engine  # noqa: E402
from bot.training.simulator.map_loader import load_runtime_map  # noqa: E402
from bot.training.simulator.rules import GameRules  # noqa: E402


class Dump:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.status = json.loads((self.folder / "game.json").read_text())["status"]
        t = self.table
        zones = sorted(t("zones"), key=lambda r: int(r["ID"]))
        members: dict[int, list[int]] = {}
        for r in t("zone_stores"):
            members.setdefault(int(r["ZONE_ID"]), []).append(int(r["STORE_ID"]))
        stores = sorted(t("stores"), key=lambda r: int(r["ID"]))
        self.snapshot = {
            "state": {"zones": [{"id": int(z["ID"]), "name": z["NAME"], "population": int(z["POPULATION"]),
                                 "storeIds": sorted(members.get(int(z["ID"]), []))} for z in zones],
                      "stores": [{"id": int(s["ID"]), "name": s["NAME"]} for s in stores]},
            "stores": [{"id": int(s["ID"]), "shelfCapacity": int(s["SHELF_CAPACITY"])} for s in stores],
            "suppliers": [{"id": int(s["ID"]), "name": s["NAME"], "pricePerUnit": int(s["PRICE_PER_UNIT"]),
                           "capacityPerTick": int(s["CAPACITY_PER_TICK"])}
                          for s in sorted(t("suppliers"), key=lambda r: int(r["ID"]))]}
        self.store_index = {int(s["ID"]): i for i, s in enumerate(stores)}
        self.supplier_index = {s["id"]: i for i, s in enumerate(self.snapshot["suppliers"])}
        teams = sorted(t("team_results"), key=lambda r: int(r["TEAM_ID"]))
        self.team_names = [r["TEAM_NAME"] for r in teams]
        self.team_index = {int(r["TEAM_ID"]): i for i, r in enumerate(teams)}
        self.results = {self.team_index[int(r["TEAM_ID"])]: r for r in teams}
        self.ticks = int(self.status["playingTicks"])

    def table(self, name):
        with open(self.folder / "db" / f"{name}.csv", newline="") as f:
            return list(csv.DictReader(f))

    def engine(self):
        return Engine(load_runtime_map(self.snapshot), list(range(len(self.team_names))),
                      starting_balance=int(self.status["startingBalance"]), playing_ticks=self.ticks,
                      rules=GameRules(auction_round_duration_ms=10_000))


def replay(dump: Dump):
    """Same owners, auction prices, price changes, contracts and cancels as in the real game."""
    engine = dump.engine()
    for r in dump.table("auction_rounds"):
        if r["WINNER_TEAM_ID"]:
            team, store = dump.team_index[int(r["WINNER_TEAM_ID"])], dump.store_index[int(r["STORE_ID"])]
            engine.teams[team].owned_stores.add(store)
            engine.store_owner[store] = team
            engine.teams[team].balance -= int(r["WINNING_BID"])
    prices, signs, cancels = {}, {}, {}
    for r in sorted(dump.table("price_changes"), key=lambda r: int(r["ID"])):
        prices.setdefault(int(r["TICK"]), []).append(r)
    for r in sorted(dump.table("contracts"), key=lambda r: int(r["ID"])):
        signs.setdefault(int(r["SUBMITTED_TICK"]), []).append(r)
        if r["CANCELLED_TICK"]:
            cancels.setdefault(int(r["CANCELLED_TICK"]), []).append(r)
    engine.phase = PLAYING
    ids, refused = {}, 0
    while engine.phase == PLAYING:
        t = engine.tick
        for r in prices.get(t, []):
            store = dump.store_index[int(r["STORE_ID"])]
            engine.set_price(engine.store_owner[store], store, int(r["PRICE"]))
        later = []
        for r in cancels.get(t, []):
            if r["ID"] in ids:
                engine.cancel_contract(dump.team_index[int(r["TEAM_ID"])], ids[r["ID"]])
            else:
                later.append(r)
        for r in signs.get(t, []):
            cid = engine.sign_contract(dump.team_index[int(r["TEAM_ID"])], dump.store_index[int(r["STORE_ID"])],
                                       dump.supplier_index[int(r["SUPPLIER_ID"])], int(r["QUANTITY_PER_TICK"]),
                                       int(r["OFFERED_PRICE"]), int(r["DURATION_TICKS"]))
            if cid is None:
                refused += 1
            else:
                ids[r["ID"]] = cid
        for r in later:
            if r["ID"] in ids:
                engine.cancel_contract(dump.team_index[int(r["TEAM_ID"])], ids[r["ID"]])
        engine.step_tick()
    return engine, refused


if __name__ == "__main__":
    dump = Dump(sys.argv[1])
    engine, refused = replay(dump)
    print(f"{dump.ticks} ticks, refused contracts in replay: {refused}")
    errors = []
    for team, row in sorted(dump.results.items(), key=lambda x: -int(x[1]["FINAL_SCORE"])):
        real, sim = int(row["TOTAL_REVENUE"]), engine.teams[team].total_revenue
        errors.append(abs(sim - real) / max(1, real))
        print(f"  {row['TEAM_NAME']:14} revenue real {real:10,} sim {sim:10,} ({(sim - real) / max(1, real):+.1%})   "
              f"net worth real {int(row['FINAL_SCORE']):10,} sim {engine.net_worth(team):10,}")
    print(f"mean absolute revenue error {sum(errors) / len(errors):.2%}")
