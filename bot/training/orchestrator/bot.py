"""OrchestratorBot: picks one rule expert before the auction (deterministic k-NN over memory) and plays it.

Reuses RuleMoEBot's expert container and open-bidding switch; the learned router is replaced by the selector.
Mid-game switching is not implemented (see notes/orchestrator.md)."""
from __future__ import annotations

from bot.training.moe_rule.bot import RuleMoEBot
from bot.training.orchestrator import features as F, memory as M, pool as P, selector as S
from bot.training.simulator.rival_styles import STYLES


class OrchestratorBot(RuleMoEBot):
    def __init__(self, team_id: int, memory_path=None, mode: str = "final", pool=None, fallback=None, k: int = 5,
                 records=None):
        super().__init__(team_id, router=None, k=10 ** 9, record=False, safe=True)
        self.pool = tuple(pool or P.POOL)
        self.fallback_name = fallback or P.FALLBACK
        self.experts = {n: STYLES[n](team_id) for n in set(self.pool) | {self.fallback_name}}
        self.memory_path, self.mode, self.k, self.records = memory_path, mode, k, records
        self.chosen = None
        self.features = None
        self.fallback_reason = None

    def configure_open_bidding(self, no_snipe: bool = False, avoid_teams=()) -> None:
        for e in self.experts.values():
            e.avoid_teams = set(avoid_teams)
            if no_snipe:
                e.cfg.update(timing="open", open_boost=False, jump_when_securing=False)

    def _pick(self, engine) -> str:
        try:
            self.features = F.game_features(engine)
            recs = self.records if self.records is not None else M.load(self.memory_path)["records"]
            return S.select(self.features, recs, self.pool, self.k, self.mode)
        except Exception as exc:  # noqa: BLE001 - never lose the game to the selector
            self.fallback_reason = f"selector: {type(exc).__name__}: {exc}"
            return self.fallback_name

    @property
    def expert(self):
        return self.experts[self.chosen]

    def decide_auction(self, engine):
        if self.chosen is None:
            self.chosen = self._pick(engine)
        return self.expert.decide_auction(engine)

    def act_playing(self, engine) -> None:
        if self.chosen is None:
            self.chosen = self._pick(engine)
        self.expert.act_playing(engine)

    def on_game_end(self, engine, board=None, source="live", game_id="") -> None:
        """board: leaderboard rows [{teamName, score}]; writes one record. Never raises."""
        try:
            me = getattr(engine, "me", None)
            rows = sorted(board or [], key=lambda r: -r["score"])
            rank = next(i + 1 for i, r in enumerate(rows) if r["teamName"] == me)
            mine = rows[rank - 1]["score"]
            rec = M.make_record(source, self.features or F.game_features(engine), self.chosen, rank, len(rows), mine,
                                True, [r["teamName"] for r in rows], game_id=game_id)
            if self.memory_path:
                M.append(self.memory_path, rec)
        except Exception as exc:  # noqa: BLE001
            print(f"orchestrator: record not saved: {exc!r}")
