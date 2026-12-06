"""Expert pool in tie-break priority order (best sweep score first); FALLBACK is the best single expert.
Numbers: openspec/changes/catalog-strategies/notes/orchestrator.md."""
CANDIDATES = ("winner", "bargain_hunter", "champion", "two_store", "monopoly_hunter", "queue_jumper", "apex", "rival_reader", "counter")
POOL = ("winner", "counter", "apex", "rival_reader", "two_store")
FALLBACK = "winner"
