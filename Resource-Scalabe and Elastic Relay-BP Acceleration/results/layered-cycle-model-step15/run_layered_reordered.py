#!/usr/bin/env python3
"""Step 15 copy of step 14 with env ORDER = .npy check order (rows of H and the syndrome are permuted before decoding). Step 14: LAYERED-schedule Relay-BP vs your FLOODING Relay-BP, same arithmetic, same shots, same gamma schedule (MEASURED-SOFTWARE iterations).
Layered variant (my own design, not bit-exact to anything): per iteration, lambda = relay blend (identical to flooding); L_v = sat_guard(lambda_v + sum of stored mu);
then checks processed one after another in index order: nu_e = sat(L_v - mu_e) , min-sum check update with the SAME saturating rule as the reference, and
L_v <- sat_guard(L_v - mu_old + mu_new) immediately, so later checks see fresh beliefs. Convergence tested after each full pass; marginals carry to the next iteration/leg as in flooding.
Legs, gamma values (first 0.125, later per-fault from the gamma generator), iteration limits (80 / 60), S=1, R=32 are unchanged.
"""
import sys, os, csv, time
from pathlib import Path
import numpy as np, pandas as pd
from numba import njit
from multiprocessing import Pool
ROOT = Path(os.environ["RBP_ROOT"]); sys.path[:0] = [str(ROOT / "reference"), str(ROOT / "results/n1-vs-n2-hardware-latency"), str(ROOT / "fpga/verification/parallel_n2")]
import run_study as rs
from fixedpoint import FixedConfig
from relay_bp_fixed import FixedRelayBPDecoder, FixedRelayConfig

@njit(cache=True)
def layered_pass(indptr, indices, Lg, mu, synd, mmin, mmax, gmin, gmax, alpha):
    tmp = np.empty(int((indptr[1:] - indptr[:-1]).max()), np.int64)
    for c in range(indptr.shape[0] - 1):
        s = indptr[c]; e = indptr[c + 1]; d = e - s
        if d == 0: continue
        ss = -1 if synd[c] else 1
        if d == 1:
            v = indices[s]; new = ss * mmax
            if new > mmax: new = mmax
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


@njit(cache=True)
def flood_checks(indptr, nu, mu, synd, mmin, mmax, alpha):
    for c in range(indptr.shape[0] - 1):
        s = indptr[c]; e = indptr[c + 1]; d = e - s
        if d == 0: continue
        ss = -1 if synd[c] else 1
        if d == 1:
            mu[s] = ss * mmax; continue
        mn = 1 << 60; sec = 1 << 60; mi = -1; neg = 0
        for k in range(d):
            x = nu[s + k]; a = -x if x < 0 else x
            if x < 0: neg += 1
            if a < mn: sec = mn; mn = a; mi = k
            elif a < sec: sec = a
        for k in range(d):
            x = nu[s + k]; n_other = neg - (1 if x < 0 else 0)
            sg = -ss if (n_other & 1) else ss
            out = sec if k == mi else mn
            out = (out * alpha + 16) >> 5
            new = sg * out
            if new < mmin: new = mmin
            if new > mmax: new = mmax
            mu[s + k] = new

def decode_flood(h, priors, syndrome, legs, dec, alpha=32):
    M = dec.fixed.coefficient_M; mmin, mmax, gmin, gmax = dec.message_min, dec.message_max, dec.guard_min, dec.guard_max
    V = h.shape[1]; prior_int = dec._sat((np.sign(priors) * np.floor(np.abs(priors) + .5)).astype(np.int64), "p")
    indptr = h.indptr.astype(np.int64); ev = h.indices.astype(np.int64)
    marg_prev = prior_int.copy(); total = 0; legs_run = 0; synd = syndrome.astype(np.uint8)
    for li, leg in enumerate(legs[:rs.R]):
        legs_run = li + 1
        g = np.full(V, float(leg.gamma)) if np.isscalar(leg.gamma) else np.asarray(leg.gamma, float)
        gi = (np.sign(g * M) * np.floor(np.abs(g * M) + .5)).astype(np.int64)
        nu = prior_int[ev].copy(); mu = np.zeros(h.nnz, np.int64); marg = marg_prev
        for it in range(1, leg.max_iterations + 1):
            lam = dec._sat(dec._round_div_array((M - gi) * prior_int + gi * marg_prev, M), "l")
            flood_checks(indptr, nu, mu, synd, mmin, mmax, alpha)
            inc = np.clip(np.bincount(ev, weights=mu, minlength=V).astype(np.int64), gmin, gmax)
            nu = np.clip(lam[ev] + inc[ev] - mu, mmin, mmax)
            marg = np.clip(lam + inc, mmin, mmax); decision = (marg <= 0).astype(np.uint8); total += 1
            resid = dec._syndrome(decision) ^ synd; marg_prev = marg
            if not resid.any(): return True, total, legs_run, decision
        marg_prev = marg
    return False, total, legs_run, decision

def decode_layered(h, priors, syndrome, legs, dec, alpha=32):
    M = dec.fixed.coefficient_M; mmin, mmax, gmin, gmax = dec.message_min, dec.message_max, dec.guard_min, dec.guard_max
    V = h.shape[1]; prior_int = dec._sat((np.sign(priors) * np.floor(np.abs(priors) + .5)).astype(np.int64), "p")
    indptr = h.indptr.astype(np.int64); indices = h.indices.astype(np.int64); ev = indices
    marg_prev = prior_int.copy(); total = 0; legs_run = 0; synd = syndrome.astype(np.uint8)
    for li, leg in enumerate(legs[:rs.R]):
        legs_run = li + 1
        g = np.full(V, float(leg.gamma)) if np.isscalar(leg.gamma) else np.asarray(leg.gamma, float)
        gi = (np.sign(g * M) * np.floor(np.abs(g * M) + .5)).astype(np.int64)
        mu = np.zeros(h.nnz, np.int64); marg = marg_prev
        for it in range(1, leg.max_iterations + 1):
            lam = dec._sat(dec._round_div_array((M - gi) * prior_int + gi * marg_prev, M), "l")
            Lg = np.clip(lam + np.bincount(ev, weights=mu, minlength=V).astype(np.int64), gmin, gmax)
            layered_pass(indptr, indices, Lg, mu, synd, mmin, mmax, gmin, gmax, alpha)
            marg = np.clip(Lg, mmin, mmax); decision = (marg <= 0).astype(np.uint8); total += 1
            resid = dec._syndrome(decision) ^ synd
            marg_prev = marg
            if not resid.any(): return True, total, legs_run, decision
        marg_prev = marg
    return False, total, legs_run, decision

ALPHA = int(os.environ.get('ALPHA', '32')); MODE = os.environ.get('MODE', 'layered')
def job(args):
    ti, seed_i, shot, sample_seed, eng = args
    h, a, priors = rs.load_problem()
    with np.load(rs.SAMPLES) as d: syn, log = d["syndromes"][seed_i, shot], d["observed_logicals"][seed_i, shot]
    if os.environ.get('ORDER'):
        od = np.load(os.environ['ORDER']); h = h[od].tocsr(); syn = syn[od]
    s = rs.seeds(sample_seed, shot)[eng]; legs, _, _ = rs.gamma_legs(s)
    dec = FixedRelayBPDecoder(h, FixedRelayConfig(fixed=FixedConfig(b=18, g=4, M=16, clip=None, separate_scale=True), leg_configs=legs, S=rs.S, R=rs.R, seed=0))
    t = time.time(); ok, it, lg, decision = (decode_layered if MODE == 'layered' else decode_flood)(h, priors, syn, legs, dec, ALPHA)
    lc = int(ok and np.array_equal(np.asarray(a @ decision).reshape(-1) & 1, log))
    return dict(sample_seed=sample_seed, shot=shot, engine=eng, lay_converged=int(ok), lay_iterations=it, lay_legs=lg, lay_logical_correct=lc, seconds=round(time.time() - t, 1))

if __name__ == "__main__":
    out = Path(sys.argv[1]); out.mkdir(parents=True); nshots = int(sys.argv[2])
    tr = pd.read_csv(ROOT / "results/canonical-n1-n2-n4-joint-sweep/canonical_trajectories.csv")
    keys = sorted({(r.sample_seed, r.seed_index, r.shot) for r in tr.itertuples()})[:nshots]
    jobs = [(i, si, sh, ss, e) for i, (ss, si, sh) in enumerate(keys) for e in (0, 1)]
    rows = []; fh = (out / "layered_vs_flooding.csv").open("w", newline=""); w = None
    with Pool(2) as p:
        for r in p.imap_unordered(job, jobs):
            f = tr[(tr.sample_seed == r["sample_seed"]) & (tr.shot == r["shot"]) & (tr.engine == r["engine"])].iloc[0]
            r.update(flood_converged=int(f.syndrome_converged), flood_iterations=int(f.iterations), flood_legs=int(f.relay_legs), flood_logical_correct=int(f.logical_correct))
            if w is None: w = csv.DictWriter(fh, fieldnames=list(r)); w.writeheader()
            w.writerow(r); fh.flush(); rows.append(r); print(len(rows), r, flush=True)
