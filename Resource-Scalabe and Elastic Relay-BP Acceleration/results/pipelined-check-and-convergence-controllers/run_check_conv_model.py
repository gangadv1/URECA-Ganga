#!/usr/bin/env python3
"""Step 25: cycle model of the request-pipelined CHECK and CONVERGENCE controllers (MODELED), calibrated against RTL simulation on the testbench graphs.
Check (pipe): per check  2q + 4 cycles (q = ceil(degree/4)); +3 per pass (first pointer fetch and finish). Original: 9c + 5q + 1.
Convergence (pipe): scoreboard mirroring the RTL (decision gathers first, then pointer, syndrome, edge-metadata reads with a 4-row ring);
 a check ends 2 cycles after its last decision gather is issued. Original: 8c + 6q + 3*retries + 1.
Both keep the single request channel (1 request/cycle, response next cycle) and the same results as the originals."""
import sys, re, csv, importlib.util
from pathlib import Path
import numpy as np
OUT = Path(__file__).resolve().parent; ROOT = OUT.parents[1]
spec = importlib.util.spec_from_file_location("bm", ROOT / "results/bank-aware-folding-layout/run_bank_aware_layout.py")
bm = importlib.util.module_from_spec(spec); sys.modules["bm"] = bm; spec.loader.exec_module(bm)
fm, P = bm.fm, bm.P

def subsets(addrs): return len(list(fm.stable_bank_subsets(addrs)))

def check_pipe_cycles(degrees): return sum(2*((d+P-1)//P) + 4 for d in degrees) + 3
def check_base_cycles(degrees): return 9*len(degrees) + 5*sum((d+P-1)//P for d in degrees) + 1

def conv_pipe_cycles(per_check):
    """per_check: list (one per detector) of lists (one per chunk) of decision-gather subset counts."""
    total = 0
    for chunks in per_check:
        nq = len(chunks); left = list(chunks); ev_issue = [None]*nq; dc = 0; ev = 0; t = 2; last = 1
        while dc < nq:
            if ev_issue[dc] is not None and t >= ev_issue[dc] + 2:
                left[dc] -= 1; last = t
                if left[dc] == 0: dc += 1
            elif ev < nq and ev - dc < 4:
                ev_issue[ev] = t; ev += 1
            t += 1
        total += last + 2
    return total + 3
def conv_base_cycles(per_check):
    c = len(per_check); q = sum(len(x) for x in per_check); r = sum(s-1 for x in per_check for s in x)
    return 8*c + 6*q + 3*r + 1

def toy():
    tb = (ROOT / "fpga/testbench/tb_relay_bp_convergence_controller_p4.sv").read_text()
    cp = [int(x) for x in re.findall(r'cp\[\d+\]=(\d+)', tb)]; ev = {int(i): int(v) for i, v in re.findall(r'ev\[(\d+)\]=(\d+)', tb)}
    ev = [ev[i] for i in range(len(ev))]
    per_check = [[subsets(ev[cp[c]+k:min(cp[c]+k+P, cp[c+1])]) for k in range(0, cp[c+1]-cp[c], P)] for c in range(len(cp)-1)]
    degs = [cp[c+1]-cp[c] for c in range(len(cp)-1)]
    return per_check, degs

def gross_rows():
    g = bm.load()
    cg = [c for k in range(g["C"]) for c in fm.chunks(g["edge_fault"][g["H"].indptr[k]:g["H"].indptr[k+1]])]
    rg = [g["edge_fault"][c] for c in fm.chunks(np.arange(g["E"], dtype=np.int64))]
    eg = [c for e in g["variable_edges"] for c in fm.chunks(e)]
    fw = 3.0*bm.pair_matrix(g["V"], cg) + 3.0*bm.pair_matrix(g["V"], rg); ew = 5.0*bm.pair_matrix(g["E"], eg)
    fwork = np.asarray(g["H"].sum(axis=0)).ravel().astype(float)*2.0; ework = np.full(g["E"], 2.0); eloc = g["fault_part"][g["edge_fault"]]
    fr, _ = bm.greedy_residues(fw, fwork, g["fault_part"], 0.25, 0.0); er, _ = bm.greedy_residues(ew, ework, eloc, 0.25, 0.0)
    original, _, _ = fm.layouts(g["H"], g["co"], g["cn"], g["fo"], g["fn"])
    rows = []
    for L in (original, bm.bank_layout("BA2", g, fr, er)):
        ph, _ = fm.profile(L, g["check_part"], g["fault_part"])
        degs = [len(e) for e in L["check_edges"]]
        per_check = [[subsets(L["edge_fault"][ch]) for ch in fm.chunks(e)] for e in L["check_edges"]]
        cb, cpipe = check_base_cycles(degs), check_pipe_cycles(degs)
        vb, vb_chk = conv_base_cycles(per_check), conv_pipe_cycles(per_check)
        assert cb == ph["check"]["estimated_cycles"] and vb == ph["convergence"]["estimated_cycles"], (cb, ph["check"]["estimated_cycles"], vb, ph["convergence"]["estimated_cycles"])
        rows.append(dict(layout=L["name"], max_check_degree=max(degs), max_chunks_per_check=max((d+P-1)//P for d in degs), check_orig=cb, check_pipe=cpipe,
                         conv_orig=vb, conv_pipe=vb_chk, variable_orig=ph["variable"]["estimated_cycles"]))
    return rows

if __name__ == "__main__":
    per_check, degs = toy()
    print("TOY graph calibration (RTL cycles at zero memory stalls):")
    print(f"  check  original: model {check_base_cycles(degs)}  RTL 229 | pipelined: model {check_pipe_cycles(degs)}  RTL 99")
    print(f"  conv   original: model {conv_base_cycles(per_check)}  RTL 280 | pipelined: model {conv_pipe_cycles(per_check)}  RTL 106")
    rows = gross_rows()
    for r in rows: print(r)
    with (OUT/"check_conv_model.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
