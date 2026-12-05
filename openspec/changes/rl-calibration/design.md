# Design

The default YAML map is copied verbatim from lmarsanu/SpiceRush main, with upstream file SHAs recorded alongside it. `SPICERUSH_CONFIG_DIR` remains the explicit override for an organizer map. The loader selects the bundled map when no override is given, so training does not depend on a sibling checkout.

Validation uses fixed seeds and reports both absolute net worth and rank against the existing heuristic pool. A short CPU run proves the pipeline; longer runs use CUDA only when visible. Simulator changes require a rule reference and a focused regression scenario. The live Go bot is left alone until simulator scores and real-server results agree.

Git workflow: one feature branch, focused commits, PR into main. Check Andrei's PR before edits that overlap his files.
