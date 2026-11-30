#!/bin/bash
cd /mnt/user-data/outputs/accuracy-frontier-step18
export SAMPLES_FILE=circuit_samples_10k.npz
python3 run_frontier.py gari pkg_p0.005 results/gari_k1_10k.csv 10000 1 > g1_10k.log 2>&1
python3 run_frontier.py gari pkg_p0.005 results/gari_k24_10k.csv 10000 24 > g24_10k.log 2>&1
python3 - <<'P'
import pandas as pd
g=pd.read_csv('results/gari_k24_10k.csv');open('fail24_10k.txt','w').write(' '.join(map(str,sorted(g[g.converged==0].shot))))
P
SHOTS="$(cat fail24_10k.txt)" python3 run_frontier.py layered pkg_p0.005 results/layered_on_gari24_fails_10k.csv 10000 > lay10k.log 2>&1
