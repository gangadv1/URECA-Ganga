#!/usr/bin/env python3
"""Step 7: spatial graph partitioning of ONE Relay-BP engine into K parallel parts (MODELED cycles, result-preserving).

Idea: the decoder math is unchanged (same messages, same phase barriers, same order of phases), so decoding results are
bit-identical by construction; only the *schedule* changes: K parts each own 1/K of the checks and faults, each with P lanes
and its own banks, and run each phase concurrently. Edges whose check and fault are in different parts ("cut edges") need a
message transfer per phase. A good min-cut therefore buys communication, a good balance buys the critical path.

Cost model (all MODELED; formulas are the archived phase formulas, verified here to equal step-1 numbers when K=1):
  check   9c+5qc+1       variable 14v+8qv+1       convergence 8c+6qc+1       relay-init 8qe+1
  (c=checks, v=faults in a part, q=sum ceil(degree/P) over the part's nodes with FULL degree, qe=ceil(edges/P))
  Bank-conflict retries are not simulated per part; per-phase retry factors measured on the whole graph (step 1, layout
  original or BA2) are applied to every part. This is an assumption. For BA2 the variable and check phases have factor 1.0.
  Local phase time = max over parts. Communication per phase = max over parts of max(messages out, messages in) / W
  (W = messages per cycle per part, default P). Reported additive (no overlap, conservative) and overlapped (max, optimistic).
  Cut-edge messages per iteration: one per cut edge in each of the check, variable and convergence phases (conservative).
Partitioners: contiguous (original index order), random_balanced, metis (bipartite, degree weights, then exact count balancing).
"""
import argparse, csv, sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy import sparse
import pymetis, warnings
warnings.filterwarnings('ignore')

def ceil_div(a, p): return -(-a // p)

def rebalance(part, nodes, k, adj_indptr, adj_indices, rng):
    """Make node counts equal (+-1) among `nodes` by moving lowest-cut-penalty nodes out of over-full parts."""
    target = len(nodes) // k
    counts = np.bincount(part[nodes], minlength=k)
    cap = np.full(k, target); cap[: len(nodes) - target * k] += 1
    for _ in range(50):
        over = [p for p in range(k) if counts[p] > cap[p]]
        if not over: break
        for p in over:
            members = nodes[part[nodes] == p]
            def gain(v):
                nb = part[adj_indices[adj_indptr[v]:adj_indptr[v + 1]]]
                return np.bincount(nb, minlength=k)
            scored = []
            for v in members:
                g = gain(v); scored.append((g[p] - g.max(), v))
            scored.sort()                                  # smallest loss first
            for _, v in scored:
                if counts[p] <= cap[p]: break
                g = gain(v); order = np.argsort(-g)
                dest = next((q for q in order if q != p and counts[q] < cap[q]), None)
                if dest is None: continue
                part[v] = dest; counts[p] -= 1; counts[dest] += 1
    return part

def partition(H, k, how, seed):
    C, V = H.shape; n = C + V
    if k == 1: return np.zeros(n, int)
    rng = np.random.default_rng(seed)
    if how == "contiguous":
        return np.concatenate([np.arange(C) * k // C, np.arange(V) * k // V])
    if how == "random_balanced":
        pc = np.arange(C) * k // C; pv = np.arange(V) * k // V
        rng.shuffle(pc); rng.shuffle(pv); return np.concatenate([pc, pv])
    # bipartite graph: nodes 0..C-1 checks, C..C+V-1 faults
    B = sparse.bmat([[None, H], [H.T, None]], format="csr")
    w = np.diff(B.indptr).astype(np.int32)
    opts = pymetis.Options(seed=seed, ufactor=30)
    _, memb = pymetis.part_graph(k, xadj=B.indptr, adjncy=B.indices, vweights=w, options=opts, recursive=False)
    part = np.asarray(memb, dtype=int)
    part = rebalance(part, np.arange(C), k, B.indptr, B.indices, rng)
    part = rebalance(part, np.arange(C, n), k, B.indptr, B.indices, rng)
    return part

def evaluate(H, part, k, P, W, calib):
    C, V = H.shape; Hc = H.tocoo()
    pc, pv = part[:C], part[C:]
    ec, ef = pc[Hc.row], pv[Hc.col]
    cut = ec != ef
    dc = np.diff(H.indptr); dv = np.diff(H.tocsc().indptr)
    c_k = np.bincount(pc, minlength=k); v_k = np.bincount(pv, minlength=k)
    qc_k = np.bincount(pc, weights=ceil_div(dc, P), minlength=k); qv_k = np.bincount(pv, weights=ceil_div(dv, P), minlength=k)
    e_k = np.bincount(ec, minlength=k)                                    # edges owned by check side
    chk = 9 * c_k + 5 * qc_k + 1
    var = 14 * v_k + 8 * qv_k + 1
    cnv = 8 * c_k + 6 * qc_k + 1
    ini = 8 * ceil_div(e_k, P) + 1
    local = dict(check=chk.max() * calib["check"], variable=var.max() * calib["variable"],
                 convergence=cnv.max() * calib["convergence"], relay_init=ini.max() * calib["relay_init"])
    out_chk = np.bincount(ec[cut], minlength=k); in_chk = np.bincount(ef[cut], minlength=k)     # check -> fault
    out_var = in_chk; in_var = out_chk                                                       # fault -> check
    comm_chk = max(out_chk.max(), in_chk.max()) / W if cut.any() else 0.0
    comm_var = comm_chk; comm_cnv = comm_chk
    iter_local = local["check"] + local["variable"] + local["convergence"]
    comm = comm_chk + comm_var + comm_cnv
    add = iter_local + comm
    ovl = sum(max(local[x], comm_chk) for x in ("check", "variable", "convergence"))
    return dict(cut_edges=int(cut.sum()), cut_fraction=float(cut.mean()), check_imbalance=float(c_k.max() / c_k.mean() - 1),
                fault_imbalance=float(v_k.max() / v_k.mean() - 1), critical_var_ratio=float(var.max() / var.mean()),
                local_cycles_per_iter=iter_local, comm_cycles_per_iter=comm, cycles_per_iter_additive=add,
                cycles_per_iter_overlapped=ovl, relay_init_cycles=local["relay_init"])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True); ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--step1-csv", type=Path, required=True)
    ap.add_argument("--traj", type=Path, default=None)
    a = ap.parse_args()
    if a.output.exists(): sys.exit("output exists")
    a.output.mkdir(parents=True)
    H = sparse.load_npz(a.root / "results/gari-same-stim-adapter/graph_cache/canonical_H.npz").tocsr()
    C, V = H.shape; E = H.nnz
    s1 = pd.read_csv(a.step1_csv); s1 = s1[s1.graph == "canonical"]
    dc = np.diff(H.indptr); dv = np.diff(H.tocsc().indptr)
    rows = []; PART_CACHE = {}
    for layout in ("ba2", "original"):
        for P in (2, 4, 8):
            r = s1[(s1.P == P) & (s1.layout == layout)].iloc[0]
            qc = ceil_div(dc, P).sum(); qv = ceil_div(dv, P).sum(); qe = ceil_div(E, P)
            ideal = dict(check=9 * C + 5 * qc + 1, variable=14 * V + 8 * qv + 1, convergence=8 * C + 6 * qc + 1, relay_init=8 * qe + 1)
            actual = dict(check=r.check_cycles, variable=r.variable_cycles, convergence=r.convergence_cycles, relay_init=r.relay_init_cycles)
            calib = {k: actual[k] / ideal[k] for k in ideal}
            assert abs(calib["check"] - 1) < 1e-12, "check formula does not reproduce step 1"
            for how in ("contiguous", "random_balanced", "metis"):
                for k in (1, 2, 4, 8, 16, 32):
                    if k == 1 and how != "contiguous": continue
                    if (how, k) not in PART_CACHE: PART_CACHE[(how, k)] = partition(H, k, how, seed=2)
                    part = PART_CACHE[(how, k)]
                    for wname, W in (("W=P", P), ("W=1", 1.0), ("W=0.25", 0.25)):
                        if layout == "original" and wname != "W=P": continue
                        m = evaluate(H, part, k, P, W=W, calib=calib)
                        base = int(r.check_cycles + r.variable_cycles + r.convergence_cycles)
                        if k == 1 and wname == "W=P": assert round(m["local_cycles_per_iter"]) == base, (m["local_cycles_per_iter"], base)
                        rows.append(dict(layout=layout, P=P, K=k, partitioner=how, link_msgs_per_cycle=wname, lanes_per_engine=k * P, **m,
                                         speedup_additive=base / m["cycles_per_iter_additive"], speedup_overlapped=base / m["cycles_per_iter_overlapped"]))
                        print(layout, P, k, how, wname, f"cut={m['cut_fraction']:.3f} iter={m['cycles_per_iter_additive']:.0f} x{rows[-1]['speedup_additive']:.2f}", flush=True)
    pd.DataFrame(rows).to_csv(a.output / "partition_sweep.csv", index=False)

if __name__ == "__main__": main()
