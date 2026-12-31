# Independent check of the alternating-cycle test against the row-permutation definition of implementability.
import itertools, numpy as np
from folding_ratio import acyclic, optimal
def perm_feasible(arcs, rows):
    # a folding pair (p,q): all rows of p must precede all rows of q in a common row order
    R = sorted({r for p, q in arcs for r in rows[p] | rows[q]}); idx = {r: i for i, r in enumerate(R)}
    out = {r: set() for r in R}
    for p, q in arcs:
        for a in rows[p]:
            for b in rows[q]: out[a].add(b)
    state = {r: 0 for r in R}
    def dfs(u):
        state[u] = 1
        for v in out[u]:
            if state[v] == 1 or (state[v] == 0 and dfs(v)): return True
        state[u] = 2; return False
    return not any(state[r] == 0 and dfs(r) for r in R)
rng = np.random.default_rng(1); bad = 0; tot = 0
for t in range(3000):
    n = int(rng.integers(5, 9)); m = int(rng.integers(3, 7))
    rows = [set(int(x) for x in np.flatnonzero(rng.random(m) < 0.4)) for _ in range(n)]
    adj = [[i != j and bool(rows[i] & rows[j]) for j in range(n)] for i in range(n)]
    cand = [(p, q) for p in range(n) for q in range(n) if p != q and not adj[p][q]]
    rng.shuffle(cand); arcs = []; used = set()
    for p, q in cand[:6]:
        if p in used or q in used: continue
        arcs.append((p, q)); used |= {p, q}
    for k in range(1, len(arcs)+1):
        tot += 1
        if acyclic(arcs[:k], adj) != perm_feasible(arcs[:k], rows): bad += 1
print("checked", tot, "folding sets; disagreements:", bad)
