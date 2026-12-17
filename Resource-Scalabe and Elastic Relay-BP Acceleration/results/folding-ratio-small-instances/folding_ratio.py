#!/usr/bin/env python3
"""Paper-style folding-ratio measurement (Ravi and Lloyd, JCSS 46, 1993) on small instances cut from the decoder graphs.
Columns = faults (variables), rows = checks. Two columns conflict if they share a check (cannot fold together).
A folding set = disjoint ordered pairs (p,q) of non-conflicting columns; it is implementable iff the mixed graph has
no alternating cycle. OPT = size of the best implementable folding set (exact search, small n only).
Folding ratio of a heuristic on an instance = OPT / (size it finds); the paper's score is the max over instances."""
import itertools, json, sys, time
import numpy as np, scipy.sparse as sp

def load(path):
    e = np.load(path)["detector_edges"]
    n, m = e[:, 0].max()+1, e[:, 1].max()+1
    return sp.csr_matrix((np.ones(len(e), np.int8), (e[:, 0], e[:, 1])), shape=(n, m))

def acyclic(arcs, adj):
    """arcs: list of (p,q). Arc i -> arc j if q_i is adjacent to p_j. Implementable iff this digraph has no cycle."""
    k = len(arcs)
    nxt = [[j for j in range(k) if adj[arcs[i][1]][arcs[j][0]]] for i in range(k)]
    state = [0]*k
    def dfs(u):
        state[u] = 1
        for v in nxt[u]:
            if state[v] == 1 or (state[v] == 0 and dfs(v)): return True
        state[u] = 2; return False
    return not any(state[i] == 0 and dfs(i) for i in range(k))

def optimal(adj, n):
    best = [0]
    def rec(i, used, arcs):
        if len(arcs) + (n - bin(used).count("1") - 0)//2 <= best[0]: return
        while i < n and used >> i & 1: i += 1
        if i >= n:
            best[0] = max(best[0], len(arcs)); return
        for j in range(i+1, n):
            if used >> j & 1 or adj[i][j]: continue
            for p, q in ((i, j), (j, i)):
                a2 = arcs + [(p, q)]
                if acyclic(a2, adj): rec(i+1, used | 1 << i | 1 << j, a2)
        rec(i+1, used | 1 << i, arcs)          # leave i unfolded
    rec(0, 0, []); return best[0]

def model(adj, n, rule, rng):
    """MODEL framework of Fig. 2. rule = (v_rule, u_rule) in {arb,max,min}; ties broken at random."""
    deg = [sum(adj[i]) for i in range(n)]
    def pick(cands, how):
        if how == "arb": return cands[rng.integers(len(cands))]
        key = max(deg[c] for c in cands) if how == "max" else min(deg[c] for c in cands)
        return rng_choice([c for c in cands if deg[c] == key], rng)
    V1 = set(range(n)); V2 = set(range(n)); arcs = []
    while V1:
        v = pick(sorted(V1), rule[0]); U1 = [u for u in sorted(V2) if u != v and not adj[v][u]]; done = False
        while U1:
            u = pick(U1, rule[1])
            if acyclic(arcs + [(v, u)], adj):
                arcs.append((v, u)); V1 -= {u, v}; V2 -= {u, v}; done = True; break
            U1.remove(u)
        if not done: V1.discard(v)
    return len(arcs)
def rng_choice(c, rng): return c[rng.integers(len(c))]

def indfold(adj, n):
    """INDFOLD: NHOOD independent set (least degree, delete neighbourhood), pair arbitrarily inside it."""
    alive = set(range(n)); I = []
    while alive:
        v = min(alive, key=lambda x: (sum(adj[x][y] for y in alive), x)); I.append(v)
        alive -= {v} | {y for y in alive if adj[v][y]}
    return len(I)//2

def instance(H, rng, n, nchecks):
    """n columns taken from the faults touching nchecks adjacent checks (so the conflict graph is non-trivial)."""
    Hc = H.tocsc(); Hr = H.tocsr()
    c0 = int(rng.integers(H.shape[1])); chosen = [c0]
    while len(chosen) < nchecks:                       # grow through shared faults
        fs = Hc.indices[Hc.indptr[chosen[-1]]:Hc.indptr[chosen[-1]+1]]
        f = int(fs[rng.integers(len(fs))]); cs = Hr.indices[Hr.indptr[f]:Hr.indptr[f+1]]
        c = int(cs[rng.integers(len(cs))])
        if c not in chosen: chosen.append(c)
    pool = sorted({int(f) for c in chosen for f in Hc.indices[Hc.indptr[c]:Hc.indptr[c+1]]})
    cols = rng.choice(pool, size=min(n, len(pool)), replace=False)
    sub = Hr[cols]; adj = (sub @ sub.T).toarray() > 0
    np.fill_diagonal(adj, False)
    return [[bool(x) for x in r] for r in adj]

if __name__ == "__main__":
    path, out = sys.argv[1], sys.argv[2]
    H = load(path); res = {}; t0 = time.time()
    rules = {"ARBITRARY": ("arb", "arb"), "MAX-MAX": ("max", "max"), "MIN-MIN": ("min", "min"),
             "MIN-MAX": ("min", "max"), "MAX-MIN": ("max", "min")}
    for n in (10, 12, 14, 16):
        rng = np.random.default_rng(n); ratios = {k: [] for k in list(rules) + ["INDFOLD"]}; opts = []; dens = []
        for t in range(60):
            adj = instance(H, rng, n, int(rng.integers(3, 6)))
            opt = optimal(adj, n)
            if opt == 0: continue
            opts.append(opt); dens.append(np.mean([sum(r) for r in adj])/(n-1))
            for k, rule in rules.items():
                sizes = [model(adj, n, rule, np.random.default_rng(s)) for s in range(5)]
                ratios[k].append(opt/max(1e-9, np.mean(sizes)))
            ratios["INDFOLD"].append(opt/max(1e-9, indfold(adj, n)))
        res[n] = {"instances": len(opts), "mean_OPT": float(np.mean(opts)), "mean_density": float(np.mean(dens)),
                  **{k: {"mean_ratio": float(np.mean(v)), "worst_ratio": float(np.max(v))} for k, v in ratios.items()}}
        print(n, json.dumps(res[n]), "t=%.0fs" % (time.time()-t0), flush=True)
    json.dump(res, open(out, "w"), indent=1)
