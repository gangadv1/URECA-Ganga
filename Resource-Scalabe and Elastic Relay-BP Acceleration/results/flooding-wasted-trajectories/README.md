# Flooding Relay-BP: wasted engine work with N parallel engines

Evidence class: modeled cycles (per-shot cycles from `results/n-scaling-canonical`, 128 shots).

`wasted_trajectories_flooding.csv` gives, for N = 1, 2, 4, 8 and 16 engines, the mean decode cycles, the mean total engine work, the mean work spent by engines that did not finish first, and the wasted fraction. Decode time is the cycle count of the first converged engine; losing engines are cancelled at that point. The wasted fraction is close to (N-1)/N (N=2: 0.50, N=4: 0.75). `make_wasted_trajectories.py` produces the table and reads `../n-scaling-canonical/per_shot_results.csv`.

Not covered: the layered design.
