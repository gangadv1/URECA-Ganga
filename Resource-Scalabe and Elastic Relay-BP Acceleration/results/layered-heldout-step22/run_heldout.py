#!/usr/bin/env python3
"""Step 22: HELD-OUT check of the layered Relay-BP variant (alpha 28/32, natural check order). MEASURED-SOFTWARE.
Fresh shots = paired_samples.npz seeds 0-3 shots 32-127 plus seed 4 (20260813) shots 0-127 = 512 shots, 2 engines each.
Tuning data (alpha, order) used only seeds 0-3 shots 0-31, so none of these shots were used to tune anything.
Decoder functions are imported unchanged from the step-14 script (copied next to this file as layered_core.py)."""
import os, sys, csv, time
from pathlib import Path
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, str(Path(__file__).resolve().parent))
import layered_core as lc
rs = lc.rs
_P = {}
def job(args):
    seed_i, shot, sample_seed, eng = args
    if "h" not in _P:
        _P["h"], _P["a"], _P["priors"] = rs.load_problem()
        with np.load(rs.SAMPLES) as d: _P["syn"] = d["syndromes"]; _P["log"] = d["observed_logicals"]
    h, a, priors = _P["h"], _P["a"], _P["priors"]
    syn, log = _P["syn"][seed_i, shot], _P["log"][seed_i, shot]
    s = rs.seeds(sample_seed, shot)[eng]; legs, _, _ = rs.gamma_legs(s)
    dec = lc.FixedRelayBPDecoder(h, lc.FixedRelayConfig(fixed=lc.FixedConfig(b=18, g=4, M=16, clip=None, separate_scale=True), leg_configs=legs, S=rs.S, R=rs.R, seed=0))
    t = time.time(); ok, it, lg, decision = lc.decode_layered(h, priors, syn, legs, dec, lc.ALPHA)
    ok_l = int(ok and np.array_equal(np.asarray(a @ decision).reshape(-1) & 1, log))
    return dict(sample_seed=sample_seed, seed_index=seed_i, shot=shot, engine=eng, converged=int(ok), iterations=it, legs=lg,
                logical_correct=ok_l, syndrome_valid_logical_error=int(ok and not ok_l), seconds=round(time.time()-t, 2))
if __name__ == "__main__":
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    with np.load(rs.SAMPLES) as d: seeds = [int(x) for x in d["sample_seeds"]]
    keys = [(si, sh, seeds[si]) for si in range(5) for sh in (range(128) if si == 4 else range(32, 128))]
    jobs = [(si, sh, ss, e) for si, sh, ss in keys for e in (0, 1)]
    print(len(keys), "fresh shots,", len(jobs), "jobs", flush=True)
    path = out / "heldout_layered.csv"; done = set(); w = None; n = 0
    if path.exists():
        import pandas as pd
        old = pd.read_csv(path); done = {(int(r.seed_index), int(r.shot), int(r.engine)) for r in old.itertuples()}
        jobs = [j for j in jobs if (j[0], j[1], j[3]) not in done]; w = True; print("resuming:", len(done), "done,", len(jobs), "left", flush=True)
    fh = path.open("a" if done else "w", newline="")
    if done: w = csv.DictWriter(fh, fieldnames=list(old.columns))
    with Pool(4) as p:
        for r in p.imap_unordered(job, jobs, chunksize=4):
            if w is None: w = csv.DictWriter(fh, fieldnames=list(r)); w.writeheader()
            w.writerow(r); fh.flush(); n += 1
            if n % 50 == 0: print(n, "done", flush=True)
