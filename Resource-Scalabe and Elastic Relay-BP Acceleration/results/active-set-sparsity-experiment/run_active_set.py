#!/usr/bin/env python3
"""Step 23: ACTIVE-SET layered Relay-BP (MEASURED-SOFTWARE work counts). Not bit-exact; an approximation to be validated.
Same decoder as step 22 (layered_core.py imported unchanged, alpha 28/32), except a check is only processed once it is 'active':
  active  <=>  its syndrome bit is 1, OR some neighbouring fault has |L_v - prior_v| > delta (belief moved away from its prior).
Once active in a leg a check stays active for that leg. Inactive checks keep message 0 (the full decoder gives them small positive messages).
Work metric = edges processed in check passes (full layered = iterations x nnz). Scan cost of inactive checks is reported separately.
Run: RBP_ROOT=<repo> python3 run_active_set.py out DELTA [nshots]   (engine 0 of the 512 step-22 held-out shots)"""
import os, sys, csv, time
from pathlib import Path
import numpy as np, pandas as pd
from numba import njit
from multiprocessing import Pool
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "layered-relay-bp-heldout-check"))
import layered_core as lc
rs = lc.rs
ALPHA = 28

@njit(cache=True)
def active_pass(indptr, indices, Lg, mu, synd, prior, act, delta, mmin, mmax, gmin, gmax, alpha, stats):
    tmp = np.empty(int((indptr[1:] - indptr[:-1]).max()), np.int64)
    for c in range(indptr.shape[0] - 1):
        s = indptr[c]; e = indptr[c + 1]; d = e - s
        if d == 0: continue
        if act[c] == 0:
            on = synd[c] == 1
            if not on:
                for k in range(d):
                    v = indices[s + k]; dv = Lg[v] - prior[v]
                    if dv < 0: dv = -dv
                    if dv > delta: on = True; break
                stats[1] += d
            if not on: continue
            act[c] = 1
        stats[0] += d; stats[2] += 1
        ss = -1 if synd[c] else 1
        if d == 1:
            v = indices[s]; new = ss * mmax
            Lg[v] = min(max(Lg[v] - mu[s] + new, gmin), gmax); mu[s] = new; continue
        mn = 1 << 60; sec = 1 << 60; mi = -1; neg = 0
        for k in range(d):
            v = indices[s + k]; x = Lg[v] - mu[s + k]
            if x < mmin: x = mmin
            if x > mmax: x = mmax
            tmp[k] = x
            a = -x if x < 0 else x
            if x < 0: neg += 1
            if a < mn: sec = mn; mn = a; mi = k
            elif a < sec: sec = a
        for k in range(d):
            x = tmp[k]
            n_other = neg - (1 if x < 0 else 0)
            sg = -ss if (n_other & 1) else ss
            out = sec if k == mi else mn
            out = (out * alpha + 16) >> 5
            new = sg * out
            if new < mmin: new = mmin
            if new > mmax: new = mmax
            v = indices[s + k]
            Lg[v] = min(max(Lg[v] - mu[s + k] + new, gmin), gmax)
            mu[s + k] = new

def decode_active(h, priors, syndrome, legs, dec, alpha, delta):
    M = dec.fixed.coefficient_M; mmin, mmax, gmin, gmax = dec.message_min, dec.message_max, dec.guard_min, dec.guard_max
    V = h.shape[1]; prior_int = dec._sat((np.sign(priors) * np.floor(np.abs(priors) + .5)).astype(np.int64), "p")
    indptr = h.indptr.astype(np.int64); indices = h.indices.astype(np.int64); ev = indices
    marg_prev = prior_int.copy(); total = 0; legs_run = 0; synd = syndrome.astype(np.uint8)
    stats = np.zeros(3, np.int64); C = h.shape[0]
    for li, leg in enumerate(legs[:rs.R]):
        legs_run = li + 1
        g = np.full(V, float(leg.gamma)) if np.isscalar(leg.gamma) else np.asarray(leg.gamma, float)
        gi = (np.sign(g * M) * np.floor(np.abs(g * M) + .5)).astype(np.int64)
        mu = np.zeros(h.nnz, np.int64); act = np.zeros(C, np.uint8); marg = marg_prev
        for it in range(1, leg.max_iterations + 1):
            lam = dec._sat(dec._round_div_array((M - gi) * prior_int + gi * marg_prev, M), "l")
            Lg = np.clip(lam + np.bincount(ev, weights=mu, minlength=V).astype(np.int64), gmin, gmax)
            active_pass(indptr, indices, Lg, mu, synd, prior_int, act, delta, mmin, mmax, gmin, gmax, alpha, stats)
            marg = np.clip(Lg, mmin, mmax); decision = (marg <= 0).astype(np.uint8); total += 1
            marg_prev = marg
            if not (dec._syndrome(decision) ^ synd).any(): return True, total, legs_run, decision, stats, float(act.mean())
        marg_prev = marg
    return False, total, legs_run, decision, stats, float(act.mean())

_P = {}
def job(args):
    seed_i, shot, sample_seed, eng, delta = args
    if "h" not in _P:
        _P["h"], _P["a"], _P["priors"] = rs.load_problem()
        with np.load(rs.SAMPLES) as d: _P["syn"] = d["syndromes"]; _P["log"] = d["observed_logicals"]
    h, a, priors = _P["h"], _P["a"], _P["priors"]
    syn, log = _P["syn"][seed_i, shot], _P["log"][seed_i, shot]
    s = rs.seeds(sample_seed, shot)[eng]; legs, _, _ = rs.gamma_legs(s)
    dec = lc.FixedRelayBPDecoder(h, lc.FixedRelayConfig(fixed=lc.FixedConfig(b=18, g=4, M=16, clip=None, separate_scale=True), leg_configs=legs, S=rs.S, R=rs.R, seed=0))
    ok, it, lg, decision, st, af = decode_active(h, priors, syn, legs, dec, ALPHA, delta)
    ok_l = int(ok and np.array_equal(np.asarray(a @ decision).reshape(-1) & 1, log))
    return dict(delta=delta, seed_index=seed_i, shot=shot, engine=eng, converged=int(ok), iterations=it, legs=lg, logical_correct=ok_l,
                processed_edges=int(st[0]), scanned_edges=int(st[1]), processed_checks=int(st[2]), final_active_frac=round(af, 4), nnz=int(h.nnz))

if __name__ == "__main__":
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); delta = int(sys.argv[2]); n = int(sys.argv[3]) if len(sys.argv) > 3 else 512
    base = pd.read_csv(HERE.parent / "layered-relay-bp-heldout-check/out/heldout_layered.csv"); base = base[base.engine == 0].sort_values(["seed_index", "shot"]).head(n)
    seeds = {}
    with np.load(rs.SAMPLES) as d: seeds = [int(x) for x in d["sample_seeds"]]
    jobs = [(int(r.seed_index), int(r.shot), seeds[int(r.seed_index)], 0, delta) for r in base.itertuples()]
    t = time.time(); rows = []
    with Pool(4) as p: rows = p.map(job, jobs, chunksize=4)
    pd.DataFrame(rows).to_csv(out / f"active_delta{delta}.csv", index=False)
    print("delta", delta, len(rows), "shots", round(time.time() - t), "s", flush=True)
