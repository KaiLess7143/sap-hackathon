"""Use one tick of forecast demand as the initial per-store stock target."""
from .apex_closeout import ApexCloseout


class ApexLean(ApexCloseout):
    def __init__(self, team_id):
        super().__init__(team_id, buffer=1.0)
