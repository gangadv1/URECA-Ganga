#!/usr/bin/env python3
"""Step 24: request-pipelined VARIABLE controller, cycle model on the real Gross access pattern. Evidence class: MODELED (structural cycles, no synthesis).
Baseline = relay_bp_variable_controller_p4.sv FSM: one request, then wait, strictly serial (14 fixed + 8 per chunk + 5 per extra bank subset per fault).
Proposed schedules keep the same fabric (ONE request per cycle, response exactly 1 cycle later, in order) and the same arithmetic, so results stay bit-exact:
  - row_start of fault v+1 = row_end of fault v (one pointer fetch, not two); scalar fetches (pointer, prior, marginal, gamma) issued back to back;
  - MU_SELECT / NU_SELECT states removed (selection is already combinational); bank subsets issued on consecutive cycles (pending mask updated at issue);
  - next-chunk permutation read overlaps the current gather.
  W=1: overlap only inside one fault.   W=2: also prefetch the next fault's reads while this fault computes and writes back.
Hazards checked in prose (README): variable phase only READS prior/gamma/pointers/mu and writes disjoint addresses (own marginal, decision, nu), so reordering is safe.
Request-to-use latency: a response returns the cycle after its request; a request that needs that data issues 2 cycles after (registered capture)."""
import importlib.util, sys, json, csv
from pathlib import Path
import numpy as np
OUT = Path(__file__).resolve().parent; ROOT = OUT.parents[1]
spec = importlib.util.spec_from_file_location("bm", ROOT / "results/bank-aware-folding-layout/run_bank_aware_layout.py")
bm = importlib.util.module_from_spec(spec); sys.modules["bm"] = bm; spec.loader.exec_module(bm)
fm, P = bm.fm, bm.P

def subsets_per_chunk(edges):
    return [len(list(fm.stable_bank_subsets(c))) for c in fm.chunks(edges)]

def baseline_cycles(per_var):
    return sum(14 + sum(8 + 5 * (s - 1) for s in subs) for subs in per_var) + 1

def schedule(per_var, W):
    """List-schedule one request/cycle. Returns cycles until the last write issues (+1)."""
    nv = len(per_var); LAT = 2
    # per variable node state
    st = [None] * nv
    def make(v):
        subs = per_var[v]
        return dict(scal=[None]*3, vpe=None, perm=[None]*len(subs), mu=[[None]*s for s in subs], mw=None, dw=None, nu=[[None]*s for s in subs], comp=None, done=None)
    for v in range(nv): st[v] = make(v)
    t = 0; oldest = 0; issued_last = 0
    def mu_issue_times(x): return [i for row in x["mu"] for i in row]
    while oldest < nv:
        did = False
        # writes first (oldest variable first)
        for v in range(oldest, min(nv, oldest + W)):
            x = st[v]
            if x["comp"] is None:
                mus = mu_issue_times(x); sc = x["scal"] + [x["vpe"]]
                if all(i is not None for i in mus) and all(i is not None for i in sc):
                    x["comp"] = max(max(mus) + LAT, max(sc) + LAT)
            if x["comp"] is not None and t >= x["comp"] + 1:
                if x["mw"] is None: x["mw"] = t; did = True; break
                if x["dw"] is None: x["dw"] = t; did = True; break
                for k, row in enumerate(x["nu"]):
                    for j in range(len(row)):
                        if row[j] is None and (j == 0 or row[j-1] is not None):
                            row[j] = t; did = True; break
                    if did: break
                if did: break
        if not did:
            for v in range(oldest, min(nv, oldest + W)):
                x = st[v]
                # permutation reads (need row_end from the vpe response)
                for k in range(len(x["perm"])):
                    if x["perm"][k] is None and x["vpe"] is not None and t >= x["vpe"] + LAT and (k == 0 or x["perm"][k-1] is not None):
                        x["perm"][k] = t; did = True; break
                if did: break
                # mu gathers
                for k, row in enumerate(x["mu"]):
                    if x["perm"][k] is None or t < x["perm"][k] + LAT: continue
                    if k > 0 and any(i is None for i in x["mu"][k-1]): continue
                    for j in range(len(row)):
                        if row[j] is None and (j == 0 or row[j-1] is not None):
                            row[j] = t; did = True; break
                    if did: break
                if did: break
                # scalars: pointer end first, then the three state reads
                if x["vpe"] is None: x["vpe"] = t; did = True; break
                for i in range(3):
                    if x["scal"][i] is None: x["scal"][i] = t; did = True; break
                if did: break
        t += 1
        while oldest < nv and st[oldest]["mw"] is not None and st[oldest]["dw"] is not None and all(i is not None for row in st[oldest]["nu"] for i in row):
            issued_last = t; oldest += 1
        if t > 50_000_000: raise RuntimeError("stuck")
    return issued_last + 1

def main():
    g = bm.load(); out = []
    cg = [c for k in range(g["C"]) for c in fm.chunks(g["edge_fault"][g["H"].indptr[k]:g["H"].indptr[k+1]])]
    rg = [g["edge_fault"][c] for c in fm.chunks(np.arange(g["E"], dtype=np.int64))]
    eg = [c for e in g["variable_edges"] for c in fm.chunks(e)]
    fw = 3.0*bm.pair_matrix(g["V"], cg) + 3.0*bm.pair_matrix(g["V"], rg); ew = 5.0*bm.pair_matrix(g["E"], eg)
    fwork = np.asarray(g["H"].sum(axis=0)).ravel().astype(float)*2.0; ework = np.full(g["E"], 2.0); eloc = g["fault_part"][g["edge_fault"]]
    fr,_ = bm.greedy_residues(fw, fwork, g["fault_part"], 0.25, 0.0); er,_ = bm.greedy_residues(ew, ework, eloc, 0.25, 0.0)
    original, _, _ = fm.layouts(g["H"], g["co"], g["cn"], g["fo"], g["fn"])
    for L in (original, bm.bank_layout("BA2", g, fr, er)):
        ph, tot = fm.profile(L, g["check_part"], g["fault_part"])
        per_var = [subsets_per_chunk(e) for e in L["variable_edges"]]
        model = ph["variable"]["estimated_cycles"]; mine = baseline_cycles(per_var)
        assert model == mine, (model, mine)
        other = ph["check"]["estimated_cycles"] + ph["convergence"]["estimated_cycles"]
        row = dict(layout=L["name"], faults=len(per_var), chunks=sum(len(s) for s in per_var), extra_subsets=sum(s-1 for ss in per_var for s in ss),
                   check_cycles=ph["check"]["estimated_cycles"], convergence_cycles=ph["convergence"]["estimated_cycles"], variable_baseline=mine)
        chan = sum(6 + len(s) + 2*sum(s) for s in per_var) - 0  # 4 scalar-ish + 2 writes + perm + mu + nu requests per fault (pointer reuse: 4 reads)
        row["variable_channel_bound"] = chan
        for W in (1, 2):
            row[f"variable_W{W}"] = schedule(per_var, W)
        for key in ("baseline", "channel_bound", "W1", "W2"):
            v = row["variable_" + key]; row["iter_" + key] = other + v
            row["variable_saving_pct_" + key] = round(100*(1 - v/mine), 1); row["iter_saving_pct_" + key] = round(100*(1 - (other+v)/(other+mine)), 1)
        out.append(row); print(row, flush=True)
    with (OUT / "pipelined_variable_model.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
if __name__ == "__main__": main()
