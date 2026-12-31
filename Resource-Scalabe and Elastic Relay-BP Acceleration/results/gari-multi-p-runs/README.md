# GARI at p=0.001-0.005 (measured-software), 2026-12-30
Official GARI single-member routine (pinned code, adapter from results/gari-same-stim-adapter), run through run_frontier.py (accuracy-frontier). p=0.003 expanded graph structure reused, llr rebuilt from each p's fault probabilities (same method as the earlier p=0.005 campaign). Ensemble = first converged of 24 seeds (approximation of the official ensemble).
Failure = not converged OR logical mismatch, under GARI's native stopping rule (checks only Z-detector rows).
- gari_10k_curve.csv: 10,000 fresh stim shots per p (seeds 20270201-05), single (k=1) and 24-seed ensemble.
- gari_paired_vs_ours.csv: GARI on the exact shots of our layered/flooding sweeps (seeds 20270102-05, 20270113 for the 3000-shot batch), with same-shot agreement counts. Our N=2 uses 2 engines, GARI ensemble uses 24 seeds, so those columns are not like-for-like.
- run_frontier_gari_patched_path.py: runner (adapter path changed to the cloud location). run_progress.txt: run log.
Results: GARI single 0/0.01%/0.10%/0.88%/3.96% (p=0.001..0.005); ensemble 0/0/0.01%/0.13%/0.74%. At p=0.003 on our 3,500 shots: GARI 6, layered 8, flooding 7 failures; same-shot only-layered 7, only-GARI 5. No ranking claimed.
