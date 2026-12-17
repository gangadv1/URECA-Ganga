#!/usr/bin/env python3
"""Hedged ("elastic") launch of Relay-BP engines, evaluated on archived per-shot, per-engine results.
Engine 0 starts at t=0. Extra engines 1..k-1 are launched only if no engine has succeeded by time T (the hedge delay).
The first syndrome-valid result wins; all other engines are cancelled at once (idealised). If every launched engine fails,
latency = the last engine to finish. Inputs: results/n-scaling-canonical/per_shot_results.csv (128 shots x 16 independent engines).
MODELED cycles (archived software-modeled completion cycles), not FPGA time. Hedge delays are set from the same shots (in-sample)."""
import numpy as np, pandas as pd, csv
from pathlib import Path
d = pd.read_csv(Path(__file__).resolve().parents[1] / "n-scaling-canonical/per_shot_results.csv"); K = 16
cyc = np.stack([d[f"e{k}_result_cycles"] for k in range(K)], 1).astype(float)
ok = np.stack([d[f"e{k}_syndrome_converged"] for k in range(K)], 1).astype(bool)
def run(start):
    on = np.isfinite(start); s = np.where(on, start, 0.0)
    fin = np.where(ok & on[None, :], s[None, :] + cyc, np.inf); lat = fin.min(1)
    last = np.where(on[None, :], s[None, :] + cyc, -np.inf).max(1); lat = np.where(np.isinf(lat), last, lat)
    # an engine launched at start[k] only exists if the shot is still undecided at that time
    started = on[None, :] & (start[None, :] < lat[:, None]) | (np.arange(K)[None, :] == 0)
    occ = np.where(started, np.minimum(np.clip(lat[:, None] - s[None, :], 0, None), cyc), 0.0).sum(1)
    return lat, occ
rows = []
def add(name, N, hedge, lat, occ):
    rows.append(dict(policy=name, peak_engines=N, hedge_delay_Mcycles=hedge, mean_Mcycles=lat.mean()/1e6, p95_Mcycles=np.percentile(lat, 95)/1e6,
                     max_Mcycles=lat.max()/1e6, engine_Mcycles_per_shot=occ.mean()/1e6, mean_engines_busy=occ.mean()/lat.mean()))
for N in (1, 2, 4, 8):
    st = np.full(K, np.inf); st[:N] = 0; add(f"fixed N={N}", N, 0, *run(st))
for pct in (50, 75, 90):
    T = np.percentile(cyc[:, 0], pct)
    for k in (2, 4, 8):
        st = np.full(K, np.inf); st[0] = 0; st[1:k] = T; add(f"hedge k={k} after engine-0 p{pct}", k, T/1e6, *run(st))
df = pd.DataFrame(rows).round(1); df.to_csv(Path(__file__).parent / "hedge_policy_results.csv", index=False); print(df.to_string(index=False))
