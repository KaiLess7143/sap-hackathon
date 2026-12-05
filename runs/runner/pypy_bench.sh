#!/bin/bash
# PyPy vs CPython on the torch-free sim path; needs /tmp/sp/cpy.json from sim_bench --out.
set -e
REPO=$(pwd)
cd /tmp/sp
V=pypy3.10-v7.3.17-linux64
curl -fsSL -o pp.tar.bz2 https://downloads.python.org/pypy/$V.tar.bz2 || curl -fsSL -o pp.tar.bz2 https://github.com/pypy/pypy/releases/download/release-pypy3.10-v7.3.17/$V.tar.bz2
tar xjf pp.tar.bz2
PP=/tmp/sp/$V/bin/pypy3
$PP -m ensurepip >/dev/null 2>&1 || true
$PP -m pip install -q pyyaml
cd "$REPO"
$PP -m bot.training.sim_bench --games 20 --out /tmp/sp/pypy.json   # includes JIT warmup
$PP -m bot.training.sim_bench --games 60 | tail -1
python -m bot.training.sim_bench --games 60 | tail -1
python - <<'PY'
import json
a, b = json.load(open("/tmp/sp/cpy.json")), json.load(open("/tmp/sp/pypy.json"))
print("BIT_IDENTICAL", a == b)
PY
