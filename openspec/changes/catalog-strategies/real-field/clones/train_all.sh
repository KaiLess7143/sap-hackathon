#!/usr/bin/env bash
# Train every policy of adaptive.py, then compare them. Run from the repo root.
set -euo pipefail
A=openspec/changes/catalog-strategies/real-field/clones/adaptive.py
PY=${PY:-bot/training/.venv/bin/python}
run() { nice "$PY" -B -u -I "$A" "$@" --generations 15 --games 5; }
for bot in winner climber; do run train --bot $bot --mode constant; done
for mode in auction price all; do run train --bot winner --mode $mode; done
run train --bot climber --mode price
run compare | tee openspec/changes/catalog-strategies/real-field/clones/results/policies_compare.txt
