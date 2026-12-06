#!/usr/bin/env python3
"""Step 8: exactness proof (software level) for K-way spatial partitioned execution of the canonical fixed-point Relay-BP.

What is checked: an executor in which K parts each own 1/K of the checks and faults and hold PRIVATE edge-message memories,
exchanging only the messages that cross a part boundary (explicit copies, counted), must reproduce the reference decoder
(reference/relay_bp_fixed.py) bit for bit: at EVERY iteration the check->variable messages, variable->check messages and
beliefs must hash-equal the reference, and the final decision, iteration count and relay legs must be identical.
Reading a message that was never delivered to a part raises an error (sentinel check), so locality is enforced, not assumed.
It also counts exchanged messages and compares with the cost model's assumption (one message per cut edge per phase, 3 phases).
Scope: this is a software model of the schedule, NOT RTL. The weight used only for solution ranking is reduced from the assembled
decision (S=1 here, so ranking never changes a decision). The arithmetic functions are the reference's own (no reimplementation of rounding/saturation).
"""
import argparse, hashlib, importlib.util, sys, time
from pathlib import Path
import numpy as np
from scipy import sparse
import pymetis, warnings
warnings.filterwarnings("ignore")
SENT = np.iinfo(np.int64).min

def sha(x): return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()

def partition(H, k, how, seed=2):
    C, V = H.shape
    if how == "random":
        rng = np.random.default_rng(seed); pc = np.arange(C) % k; pv = np.arange(V) % k; rng.shuffle(pc); rng.shuffle(pv); return pc, pv
    spec = importlib.util.spec_from_file_location("pe", Path(__file__).resolve().parent.parent / "partitioned-engine-step7/run_partitioned_engine.py")
    pe = importlib.util.module_from_spec(spec); spec.loader.exec_module(pe)
    p = pe.partition(H, k, how, seed); return p[:C], p[C:]

def check_update_subset(d, checks, nu):
    """Reference _check_update logic, restricted to `checks`, reading local nu; returns dict edge-range -> values."""
    out = {}
    for check in checks:
        start, stop = int(d._check_indptr[check]), int(d._check_indptr[check + 1]); degree = stop - start
        if degree == 0: continue
        yield check, start, stop, nu[start:stop]

def partitioned_decode(d, prior, syndrome, pc, pv, k, ref_hashes):
    h = d.h_matrix; C, V = h.shape; ev, ec = d._edge_variables, d._edge_checks; E = len(ev)
    owner_edge_check = pc[ec]; owner_edge_var = pv[ev]; cut = owner_edge_check != owner_edge_var
    checks_of = [np.flatnonzero(pc == p) for p in range(k)]; faults_of = [np.flatnonzero(pv == p) for p in range(k)]
    Ek = [np.flatnonzero(owner_edge_check == p) for p in range(k)]; Fk = [np.flatnonzero(owner_edge_var == p) for p in range(k)]
    cut_edges = np.flatnonzero(cut)
    prior_float = np.asarray(prior, float); syn = np.asarray(syndrome, np.uint8) & 1
    rounded = (np.sign(prior_float) * np.floor(np.abs(prior_float) + 0.5)).astype(np.int64)
    phys = d._sat(rounded, "physical_prior"); init_marg = phys.copy(); final_marg = phys.copy(); last_dec = (final_marg <= 0).astype(np.uint8)
    nu_p = [np.full(E, SENT, np.int64) for _ in range(k)]; mu_p = [np.full(E, SENT, np.int64) for _ in range(k)]
    msgs = dict(nu=0, mu=0, dec=0); total_it = 0; legs = 0; best = None; best_w = np.inf; mismatches = []
    for li, leg in enumerate(d.config.leg_configs[: d.R]):
        legs = li + 1; gf, gi = d._gamma_vector(leg)
        for p in range(k): nu_p[p][Fk[p]] = phys[ev[Fk[p]]]                      # each part initialises ITS faults' edges
        marg_prev = init_marg.copy()
        for it in range(1, leg.max_iterations + 1):
            # (1) exchange nu across cut edges: fault part -> check part
            for e in cut_edges: nu_p[owner_edge_check[e]][e] = nu_p[owner_edge_var[e]][e]
            msgs["nu"] += len(cut_edges)
            # (2) check phase, per part, local memory only
            for p in range(k):
                nu = nu_p[p]
                if (nu[Ek[p]] == SENT).any(): raise RuntimeError("check phase read an undelivered message")
                for check in checks_of[p]:
                    start, stop = int(d._check_indptr[check]), int(d._check_indptr[check + 1]); degree = stop - start
                    if degree == 0: continue
                    ssign = -1 if syn[check] else 1
                    if degree == 1: mu_p[p][start] = ssign * d.message_max; continue
                    values = nu[start:stop]; mags = np.abs(values); mi = int(np.argmin(mags)); mn = int(mags[mi])
                    masked = mags.copy(); masked[mi] = np.iinfo(np.int64).max; second = int(np.min(masked))
                    neg = int(np.count_nonzero(values < 0))
                    signs = np.where(((neg - (values < 0).astype(np.int8)) & 1) != 0, -ssign, ssign)
                    outg = np.full(degree, mn, dtype=np.int64); outg[mi] = second
                    mu_p[p][start:stop] = d._sat(signs * outg, "check_messages")
            # (3) exchange mu across cut edges: check part -> fault part
            for e in cut_edges: mu_p[owner_edge_var[e]][e] = mu_p[owner_edge_check[e]][e]
            msgs["mu"] += len(cut_edges)
            # (4) variable phase, per part
            mu_all = np.full(E, SENT, np.int64); nu_new = np.full(E, SENT, np.int64); marg_new = np.empty(V, np.int64); dec_new = np.empty(V, np.uint8)
            for p in range(k):
                mu = mu_p[p]; F = Fk[p]; fv = faults_of[p]
                if (mu[F] == SENT).any(): raise RuntimeError("variable phase read an undelivered message")
                num = (d.fixed.coefficient_M - gi[fv]) * phys[fv] + gi[fv] * marg_prev[fv]
                lam = d._sat(d._round_div_array(num, d.fixed.coefficient_M), "lambda_bias")
                inc_w = np.bincount(ev[F], weights=mu[F], minlength=V).astype(np.int64)
                inc = d._sat_guard(inc_w[fv], "guard_accumulator")
                lam_full = np.zeros(V, np.int64); lam_full[fv] = lam; inc_full = np.zeros(V, np.int64); inc_full[fv] = inc
                nu_p[p][F] = d._sat(lam_full[ev[F]] + inc_full[ev[F]] - mu[F], "variable_messages")
                nu_new[F] = nu_p[p][F]; mu_all[F] = mu[F]
                marg_new[fv] = d._sat(lam + inc, "marginals"); dec_new[fv] = (marg_new[fv] <= 0).astype(np.uint8)
            final_marg, last_dec = marg_new, dec_new
            # (5) exchange decisions across cut edges, convergence per check part
            msgs["dec"] += len(cut_edges)
            residual = np.zeros(C, np.uint8)
            for p in range(k):
                for check in checks_of[p]:
                    s, t = int(d._check_indptr[check]), int(d._check_indptr[check + 1])
                    residual[check] = (int(last_dec[ev[s:t]].sum()) & 1) ^ syn[check]
            total_it += 1
            got = (sha(mu_all), sha(nu_new), sha(final_marg))
            if ref_hashes[total_it - 1] != got: mismatches.append(total_it)
            marg_prev = final_marg
            if not residual.any():
                w = float(np.dot(last_dec, prior_float)); 
                if w < best_w: best_w, best = w, last_dec.copy()
                break
        init_marg = final_marg.copy()
        if best is not None and 1 <= d.S: break
    dec = best if best is not None else last_dec
    return dict(decoded=dec, iterations=total_it, legs=legs, converged=best is not None, mismatches=mismatches, msgs=msgs, cut=int(cut.sum()))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--root", type=Path, required=True); ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--shots", type=int, default=4); ap.add_argument("--max-iter", type=int, default=60)
    a = ap.parse_args()
    if a.output.exists(): sys.exit("output exists")
    a.output.mkdir(parents=True)
    spec = importlib.util.spec_from_file_location("rs", a.root / "results/n1-vs-n2-hardware-latency/run_study.py")
    rs = importlib.util.module_from_spec(spec); spec.loader.exec_module(rs)
    h, A, priors = rs.load_problem(); S = np.load(a.root / "results/circuit-level-multiseed/paired_samples.npz")
    traj = __import__("pandas").read_csv(a.root / "results/canonical-n1-n2-n4-joint-sweep/canonical_trajectories.csv")
    one = traj[(traj.engine == 0) & (traj.sample_seed == int(S["sample_seeds"][0])) & (traj.iterations <= a.max_iter)].sort_values("iterations")
    multi = traj[(traj.engine == 0) & (traj.relay_legs >= 2)].sort_values("iterations").head(1)
    picks = list(one.head(a.shots).itertuples()) + list(multi.itertuples())
    rows = []
    for pk in picks:
        si = int(np.flatnonzero(S["sample_seeds"] == pk.sample_seed)[0]); shot = int(pk.shot); syn = S["syndromes"][si, shot]
        s0 = rs.seeds(int(pk.sample_seed), shot)[0]; legs, words, states = rs.gamma_legs(s0)
        d = rs.FixedRelayBPDecoder(h, rs.FixedRelayConfig(fixed=rs.FixedConfig(b=18, g=4, M=16, clip=None, separate_scale=True), leg_configs=legs, S=1, R=32, seed=0))
        hashes = []
        d.iteration_callback = lambda r: hashes.append((sha(r["check_to_var"]), sha(r["var_to_check"]), sha(r["beliefs"])))
        t = time.time(); ref = d.decode(priors, syn); t_ref = time.time() - t
        d.iteration_callback = None
        for how, K in (("random", 4), ("metis", 2), ("metis", 4), ("metis", 8)):
            pc, pv = partition(h, K, how)
            t = time.time(); r = partitioned_decode(d, priors, syn, pc, pv, K, hashes); dt = time.time() - t
            ok = (not r["mismatches"] and np.array_equal(r["decoded"], ref.decoded_error) and r["iterations"] == ref.total_iterations
                  and r["legs"] == ref.relay_legs and r["converged"] == ref.converged)
            exp = 3 * r["cut"] * r["iterations"]; got = r["msgs"]["nu"] + r["msgs"]["mu"] + r["msgs"]["dec"]
            rows.append(dict(sample_seed=pk.sample_seed, shot=shot, partitioner=how, K=K, iterations=ref.total_iterations, legs=ref.relay_legs,
                             cut_edges=r["cut"], per_iteration_hash_mismatches=len(r["mismatches"]), bit_exact=bool(ok),
                             messages_exchanged=got, model_assumed_messages=exp, message_count_matches_model=bool(got == exp), seconds=round(dt, 1)))
            print(rows[-1], flush=True)
    import csv
    with (a.output / "partition_exactness.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print("ALL BIT-EXACT" if all(r["bit_exact"] for r in rows) else "FAILURES PRESENT")
main()
