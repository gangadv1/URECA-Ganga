#!/usr/bin/env python3
"""Step 18: accuracy at higher physical noise. Decode circuit-level shots of a generated package with GARI (official single-member routine, pinned code) or layered/flooding Relay-BP,
scored on LOGICAL correctness. Usage: python run_frontier.py <mode gari|layered|flood> <pkg_dir> <out.csv> <nshots> [members]
GARI uses the p=0.003 expanded graph structure (identical circuit topology; verified same detector/observable incidence) with llr rebuilt from the package's own fault probabilities.
GARI ensemble = first converged of `members` seeds of the official single-member routine (approximation of the official ensemble; seeds 1..members)."""
import sys, os, csv, time
from pathlib import Path
import numpy as np
from scipy import sparse
from multiprocessing import Pool
MODE, PKG, OUT, NSH = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]); MEM = int(sys.argv[5]) if len(sys.argv) > 5 else 1
ROOT = Path("/home/claude/URECA-Ganga/Resource-Scalabe and Elastic Relay-BP Acceleration"); HERE = Path(__file__).resolve().parent
GARI_AD = HERE.parent / "gari-640-step17" / "adapter"
with np.load(PKG / os.environ.get("SAMPLES_FILE", "circuit_samples.npz")) as d: SYN, LOG = d["detectors"], d["observables"]
with np.load(PKG / "faults.npz") as d: PROB = d["probabilities"].copy()
_g = None
def gari_init():
    global _g
    if _g is None:
        sys.path.insert(0, str(GARI_AD)); import gari_adapter as G
        a = G.GariSameStimAdapter(); dd = a._data
        pr = np.full(dd["llr"].shape[0], 0.5); nx, nz = a.nx, a.nz; k = nx + nz
        o2c = dd["official_to_canonical"]
        pr[k:k + nx] = PROB[o2c[dd["pure_A"]]]; pr[k + nx:2 * k] = PROB[o2c[dd["pure_B"]]]; pr[2 * k:] = PROB[o2c[dd["mixed_Y"]]]
        a._data = dict(dd); a._data["llr"] = np.log((1 - pr) / pr); _g = (a, G)
    return _g
def gari_job(i):
    a, G = gari_init(); syn = SYN[i]; b = a.transform(syn); win = None; iters = 0
    for s in range(1, MEM + 1):
        c, it, _ = a._official.ldpc_dec_msaa_quantum_serial_big_matrix_c(a._data["llr"], G.LIMIT, a._data["Hrows"], a._data["Hcols"], G.ALPHA, b, s, (a.m, a.n), (a.mx, a.nx), custom_random_schedule_HBP=G.SCHEDULE, early_stopping=True)
        iters += int(it)
        if it < G.LIMIT: win = (c, int(it)); break
    if win is None: return dict(shot=i, converged=0, iterations=iters, logical_correct=0)
    pred = (a._data["l_dz"] @ win[0][a.nx:a.nx + a.nz]) % 2
    return dict(shot=i, converged=1, iterations=win[1], logical_correct=int(np.array_equal(pred, LOG[i])))
def relay_init():
    sys.path[:0] = [str(ROOT / "reference"), str(ROOT / "results/n1-vs-n2-hardware-latency"), str(ROOT / "fpga/verification/parallel_n2"), str(HERE.parent / "layered-relay-step14")]
    os.environ["RBP_ROOT"] = str(ROOT)
    import run_layered_relay as L
    with np.load(PKG / "edge_lists.npz") as d: de, oe = d["detector_edges"], d["observable_edges"]
    h = sparse.csr_matrix((np.ones(len(de), np.uint8), (de[:, 1], de[:, 0])), shape=(1728, 67752)); a = sparse.csr_matrix((np.ones(len(oe), np.uint8), (oe[:, 1], oe[:, 0])), shape=(12, 67752))
    return L, h, a, np.log((1 - PROB) / PROB)
_r = None
def relay_job(args):
    global _r
    i, eng = args
    if _r is None: _r = relay_init()
    L, h, a, priors = _r; rs = L.rs
    s = rs.seeds(20261116, i)[eng]; legs, _, _ = rs.gamma_legs(s)
    dec = L.FixedRelayBPDecoder(h, L.FixedRelayConfig(fixed=L.FixedConfig(b=18, g=4, M=16, clip=None, separate_scale=True), leg_configs=legs, S=rs.S, R=rs.R, seed=0))
    ok, it, lg, decision = (L.decode_layered if MODE == "layered" else L.decode_flood)(h, priors, SYN[i], legs, dec, 28 if MODE == "layered" else 32)
    return dict(shot=i, engine=eng, converged=int(ok), iterations=it, legs=lg, logical_correct=int(ok and np.array_equal(np.asarray(a @ decision).reshape(-1) & 1, LOG[i])))
if __name__ == "__main__":
    SH = [int(x) for x in os.environ["SHOTS"].split()] if os.environ.get("SHOTS") else list(range(NSH))
    jobs = SH if MODE == "gari" else [(i, e) for i in SH for e in (0, 1)]
    fn = gari_job if MODE == "gari" else relay_job
    fh = OUT.open("w", newline=""); w = None; n = 0
    with Pool(2) as p:
        for r in p.imap_unordered(fn, jobs, chunksize=2):
            if w is None: w = csv.DictWriter(fh, fieldnames=list(r)); w.writeheader()
            w.writerow(r); fh.flush(); n += 1
            if n % 100 == 0: print(n, r, flush=True)
