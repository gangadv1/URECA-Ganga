#!/usr/bin/env python3
"""Shared Relay-BP engine pool: fixed-N launch vs hedged ("elastic") launch under Poisson load.
MODELED cycles. Service times are resampled from archived per-shot, per-engine results
(results/n-scaling-canonical/per_shot_results.csv, 128 shots x 16 engines): each job draws a random shot and a random
permutation of the 16 engine columns, so the single-engine mean here is the pooled mean over engines (~646M), not engine-0's (727M).
Policies: fixed N = job waits for N free engines (FCFS), holds them until first success (cancel is instant).
hedge k @T = job takes 1 engine; if no success by T after its start, it grabs up to k-1 idle engines (never preempts waiting jobs);
all engines are released when the job ends. A failed engine is held until the job ends (slightly conservative).
Usage: python3 pool_policy_sim.py <per_shot_results.csv> <out.csv>"""
import sys, heapq, collections
import numpy as np, pandas as pd
d = pd.read_csv(sys.argv[1]); K = 16
cyc = np.stack([d[f"e{k}_result_cycles"] for k in range(K)], 1).astype(float) / 1e6   # Mcycles
ok = np.stack([d[f"e{k}_syndrome_converged"] for k in range(K)], 1).astype(bool)
S = len(d); T50 = np.percentile(cyc, 50); T75 = np.percentile(cyc, 75)

def sim(E, policy, lam, njobs=20000, seed=0):
    rng = np.random.default_rng(seed)
    arr = np.cumsum(rng.exponential(1 / lam, njobs)); shot = rng.integers(0, S, njobs)
    perm = np.array([rng.permutation(K) for _ in range(njobs)])
    ev = [(arr[i], 0, i) for i in range(njobs)]; heapq.heapify(ev)
    free = E; q = collections.deque(); done = np.full(njobs, np.nan); busy = 0.0
    start = np.zeros(njobs); held = np.zeros(njobs, int)
    def rel_finish(j, starts):
        c = cyc[shot[j], perm[j, :len(starts)]]; o = ok[shot[j], perm[j, :len(starts)]]; f = np.array(starts) + c
        return f[o].min() if o.any() else f.max()
    def try_start(t):
        nonlocal free
        need = policy[1] if policy[0] == 'fixed' else 1
        while q and free >= need:
            j = q.popleft(); free -= need; start[j] = t; held[j] = need
            if policy[0] == 'fixed': heapq.heappush(ev, (t + rel_finish(j, [0] * need), 2, j))
            else:
                c0 = cyc[shot[j], perm[j, 0]]
                if ok[shot[j], perm[j, 0]] and c0 <= policy[2]: heapq.heappush(ev, (t + c0, 2, j))
                else: heapq.heappush(ev, (t + policy[2], 1, j))
    while ev:
        t, ty, j = heapq.heappop(ev)
        if ty == 0: q.append(j); try_start(t)
        elif ty == 1:
            extra = min(policy[1] - 1, free); free -= extra; held[j] = 1 + extra
            heapq.heappush(ev, (start[j] + rel_finish(j, [0] + [policy[2]] * extra), 2, j))
        else:
            done[j] = t; free += held[j]; busy += held[j] * (t - start[j]); try_start(t)
    soj = done - arr; w = slice(njobs // 10, None)
    return soj[w].mean(), np.percentile(soj[w], 99), busy / (E * done.max()), busy / njobs

pols = [('fixed N=1', ('fixed', 1)), ('fixed N=2', ('fixed', 2)), ('fixed N=4', ('fixed', 4)), ('fixed N=8', ('fixed', 8)),
        ('hedge k=4 @p50', ('hedge', 4, T50)), ('hedge k=8 @p50', ('hedge', 8, T50)), ('hedge k=8 @p75', ('hedge', 8, T75))]
rows = []
for E in (8, 16):
    for lam_g in (0.5, 1, 2, 3, 4, 5, 6, 8):
        for name, p in pols:
            m, p99, u, work = sim(E, p, lam_g / 1000)
            rows.append(dict(pool_engines=E, arrivals_per_Gcycle=lam_g, policy=name, mean_latency_Mcycles=m,
                             p99_latency_Mcycles=p99, engine_utilisation=u, engine_Mcycles_per_shot=work))
R = pd.DataFrame(rows).round(2); R.to_csv(sys.argv[2], index=False)
for E in (8, 16):
    for col in ('mean_latency_Mcycles', 'p99_latency_Mcycles', 'engine_utilisation'):
        print(f"E={E} {col}"); print(R[R.pool_engines == E].pivot(index='arrivals_per_Gcycle', columns='policy', values=col).round(2 if col == 'engine_utilisation' else 0).to_string())
