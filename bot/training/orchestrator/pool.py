"""Expert pool in tie-break priority order; FALLBACK is the best single expert (see notes/orchestrator.md)."""
CANDIDATES = ("winner", "bargain_hunter", "champion", "two_store", "monopoly_hunter", "queue_jumper", "apex", "rival_reader", "counter")
POOL = CANDIDATES  # replaced by the screened pool after the sweep
FALLBACK = POOL[0]
