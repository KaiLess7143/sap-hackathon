#!/bin/bash
# Reproduces every table of 06-champion-ablation.md (~1 h on 10 cores).
set -e
cd "$(dirname "$0")/.."
source "/Users/vic/Documents/hackathon sap/sap-hackathon/bot/training/.venv/bin/activate"
export PYTHONPATH="/Users/vic/Documents/hackathon sap/sim-ref:$PWD"
R=champion/results
F=naive_heavy,mixed,sharks,copy_mixed,copy_sharks,copy_all
J=9
python -m champion.verify_mechanics > $R/verify.txt
python -m champion.run_ablation --exp probe --games 200 --sizes 20 --fields $F --jobs $J --json $R/probe20.json > $R/probe20.md
python -m champion.run_ablation --exp probe --games 100 --sizes 8,16,24 --fields $F --jobs $J --json $R/probe_8_16_24.json > $R/probe_8_16_24.md
python -m champion.run_ablation --exp ablation --games 200 --sizes 20 --fields $F --jobs $J --json $R/ablation20.json > $R/ablation20.md
python -m champion.run_ablation --exp ablation --games 100 --sizes 8,24 --fields $F --jobs $J --json $R/ablation_8_24.json > $R/ablation_8_24.md
TV=a:doc05_rule,a:no_dnq_safety,a:secure_first,s:monopoly,s:bigzone,p:33,p:38,p:45,p:50,p:no_shield,p:undercut,q:premium0,q:premium2,q:not_fast,q:no_tick0,r:no_cycle,e:no_endgame
for T in 100 200; do
  python -m champion.run_ablation --exp ablation --ticks $T --games 100 --sizes 20,8 --fields mixed,sharks,copy_sharks \
    --variants $TV --jobs $J --json $R/ablation_T$T.json > $R/ablation_T$T.md
done
# self-play (copycats run the probe's own variant)
python -m champion.run_ablation --exp ablation --games 100 --sizes 20 --fields copy_mixed,copy_sharks,copy_all --copy-self \
  --variants a:doc05_rule,a:secure_first,a:secure_frac50,a:secure_frac85,a:cap_snipe_always,p:33,p:45,r:no_cycle,q:premium2 \
  --jobs $J --json $R/selfplay20.json > $R/selfplay20.md
