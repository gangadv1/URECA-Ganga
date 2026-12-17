#!/usr/bin/env python3
"""Step 17: official GARI (pinned, unchanged, single member, p=0.003 stored shots) on ALL 640 stored shots, scored for syndrome convergence and logical correctness.
Usage: python run_gari_640.py <outdir> <adapter_dir> <paired_samples.npz> [nproc]"""
import sys, os, time, csv
from pathlib import Path
import numpy as np
from multiprocessing import Pool
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); AD = Path(sys.argv[2]); NPZ = sys.argv[3]; NP = int(sys.argv[4]) if len(sys.argv) > 4 else 2
for need in (AD / "gari_adapter.py", AD / "official_gari" / "my_decoders" / "hbplib_wrapper_v2.py", AD / "graph_cache" / "decoder_inputs.npz", Path(NPZ)):
    if not need.exists():
        sys.exit(f"MISSING: {need}\nRun from the project folder, or pass full paths. Current folder: {Path.cwd()}")
sys.path.insert(0, str(AD))
import gari_adapter
_a = None
def job(a):
    global _a
    si, shot, seed, syn, log = a
    if _a is None: _a = gari_adapter.GariSameStimAdapter()
    t = time.time(); r = _a.decode(syn)
    return dict(sample_seed=seed, shot=shot, converged=int(r.native_converged), iterations=r.iterations, logical_correct=int(r.native_converged and np.array_equal(r.predicted_observables, log)),
                full_syndrome_valid=int(r.full_syndrome_valid), seconds=round(time.time() - t, 2))
if __name__ == "__main__":
    d = np.load(NPZ); jobs = [(si, sh, int(d["sample_seeds"][si]), d["syndromes"][si, sh], d["observed_logicals"][si, sh]) for si in range(5) for sh in range(128)]
    fh = (out / "gari_k1_640.csv").open("w", newline=""); w = None; n = 0
    with Pool(NP) as p:
        for r in p.imap(job, jobs, chunksize=4):
            if w is None: w = csv.DictWriter(fh, fieldnames=list(r)); w.writeheader()
            w.writerow(r); fh.flush(); n += 1
            if n % 40 == 0: print(n, r, flush=True)
