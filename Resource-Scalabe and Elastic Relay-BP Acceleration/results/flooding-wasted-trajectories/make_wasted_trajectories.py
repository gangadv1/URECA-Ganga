# Wasted engine work in the flooding baseline. Input: ../n-scaling-canonical/per_shot_results.csv
# decode time = cycles of the first converged engine (all-fail: slowest engine); engine work = sum over engines of
# min(engine cycles, decode time) (losing engines are cancelled at the win); wasted = work - decode time.
import pandas as pd, numpy as np
d=pd.read_csv('../n-scaling-canonical/per_shot_results.csv'); rows=[]
for N in [1,2,4,8,16]:
    cyc=np.stack([d[f'e{k}_result_cycles'] for k in range(N)],1).astype(float)
    conv=np.stack([d[f'e{k}_syndrome_converged'] for k in range(N)],1).astype(bool)
    win=np.where(conv,cyc,np.inf).min(1); dec=np.where(np.isfinite(win),win,cyc.max(1))
    work=np.minimum(cyc,dec[:,None]).sum(1)
    rows.append(dict(N=N,shots=len(d),converged=int(np.isfinite(win).sum()),mean_decode_cycles=dec.mean(),p99_decode_cycles=np.percentile(dec,99),
      mean_engine_work=work.mean(),mean_wasted=(work-dec).mean(),wasted_fraction=(work-dec).mean()/work.mean(),
      shots_exactly_one_engine_converged=int((conv.sum(1)==1).sum())))
pd.DataFrame(rows).to_csv('wasted_trajectories_flooding.csv',index=False)
