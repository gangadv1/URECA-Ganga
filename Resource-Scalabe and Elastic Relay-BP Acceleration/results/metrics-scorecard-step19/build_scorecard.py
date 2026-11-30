"""All-metrics scorecard: latency, accuracy, speed, memory/resources. Each cell tagged with evidence class."""
import pandas as pd, numpy as np, math, json
O='/mnt/user-data/outputs/'
F=274e6              # GARI paper clock (paper-reported). Applied to ALL designs as an ASSUMPTION for equal-clock comparison.
GARI_CPI=1738        # 1728 checks + 10 pipeline fill (paper-reported)
def wilson(k,n,z=1.96):
    p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return max(0,c-h),min(1,c+h)
def stats(x): x=np.asarray(x,float); return dict(mean=x.mean(),median=np.median(x),p99=np.percentile(x,99),max=x.max())
rows=[]
def add(name,pe,n,fails,cyc,res,ev):
    lo,hi=wilson(fails,n); s=stats(cyc)
    rows.append(dict(design=name,physical_p=pe,shots=n,logical_failures=fails,LER=fails/n,LER_lo=lo,LER_hi=hi,
      cycles_mean=s['mean'],cycles_median=s['median'],cycles_p99=s['p99'],cycles_max=s['max'],
      us_mean_at_274MHz=s['mean']/F*1e6,us_p99_at_274MHz=s['p99']/F*1e6,**res,evidence=ev))
# --- GARI single member, p=0.005, 10k (measured software iters x paper cycles/iter)
g1=pd.read_csv(O+'accuracy-frontier-step18/results/gari_k1_10k.csv')
gres=dict(LUT=122393,FF=111697,BRAM36=704,DSP='not reported',resource_src='GARI paper Table III, 1 core on VU29P')
add('GARI 1 member',0.005,len(g1),int((g1.logical_correct==0).sum()),g1.iterations*GARI_CPI,gres,'accuracy+iterations: measured software; cycles: paper cycles/iter x measured iters; resources: paper-reported')
try:
    g24=pd.read_csv(O+'accuracy-frontier-step18/results/gari_k24_10k.csv')
    if len(g24)==10000:
        g24=g24.assign(iterations=np.where(g24.converged==1,g24.iterations,400))
        add('GARI 24-member ensemble (approx: first converged of seeds 1..24)',0.005,10000,int((g24.logical_correct==0).sum()),g24.iterations*GARI_CPI,
            dict(LUT=122393*24,FF=111697*24,BRAM36=704*24,DSP='not reported',resource_src='24 x one core (paper: 8 x VCU19P)'),
            'accuracy: measured software; cycles: parallel-latency approximated by winning member; resources: arithmetic on paper numbers')
        fails=sorted(g24[g24.logical_correct==0].shot)
        lay=pd.read_csv(O+'accuracy-frontier-step18/results/layered_on_gari24_fails_10k.csv')
except Exception as e: print('k24/hybrid pending',e)
# --- GARI single member at p=0.003, 640 shots (measured; 638/640 correct, mean 7.6 iters)
add('GARI 1 member',0.003,640,2,np.full(640,7.6*GARI_CPI),gres,'accuracy: measured software (Mac and Linux agree); cycles: paper cycles/iter x mean iters (mean only; median/p99 not per-shot here)')
for k in ['cycles_median','cycles_p99','cycles_max','us_p99_at_274MHz']: rows[-1][k]=np.nan
# --- Relay-BP flooding as built (N=2,P=4, BA2 layout): modeled cycles, p=0.003 128 shots
np_=pd.read_csv(O+'common-timing-and-np-step4/np_sweep.csv'); r=np_[(np_.layout=='ba2')&(np_.N==2)&(np_.P==4)].iloc[0]
rows.append(dict(design='Relay-BP flooding as built (N=2,P=4,BA2)',physical_p=0.003,shots=int(r.shots),logical_failures=int(r.shots-r.logical_correct),
  LER=(r.shots-r.logical_correct)/r.shots,LER_lo=wilson(int(r.shots-r.logical_correct),int(r.shots))[0],LER_hi=wilson(int(r.shots-r.logical_correct),int(r.shots))[1],
  cycles_mean=r.mean_cycles,cycles_median=r.median_cycles,cycles_p99=r.p99_cycles,cycles_max=r.max_cycles,
  us_mean_at_274MHz=r.mean_cycles/F*1e6,us_p99_at_274MHz=r.p99_cycles/F*1e6,LUT='not synthesized',FF='not synthesized',BRAM36=int(r.engines_bram36_ideal_analytical),DSP='not synthesized',
  resource_src='BRAM36: ideal analytical, 2 engines',evidence='accuracy+iterations: measured software; cycles: modeled; BRAM: analytical'))
# --- Layered Relay-BP, W=256 (modeled), p=0.003 128 shots
L=pd.read_csv(O+'layered-cycle-model-step15/results/w256_lat8_summary.csv')
for sc in ['optimistic','middle']:
    q=L[(L.order=='reordered')&(L.N==2)&(L.scen==sc)].iloc[0]
    rows.append(dict(design=f'Layered Relay-BP N=2 W=256 ({sc})',physical_p=0.003,shots=128,logical_failures=np.nan,LER=np.nan,LER_lo=np.nan,LER_hi=np.nan,
      cycles_mean=q['mean'],cycles_median=q['median'],cycles_p99=q['p99'],cycles_max=q['max'],us_mean_at_274MHz=q['mean']/F*1e6,us_p99_at_274MHz=q['p99']/F*1e6,
      LUT='~67.6k datapath only (extrapolated)',FF='n/a',BRAM36='not estimated',DSP='~256 (extrapolated)',resource_src='Yosys on RTL datapath W=16..128, excludes memory/control',
      evidence='128/128 syndrome-converged (measured software; logical correctness not checked); cycles: modeled; LUT/DSP: partial synthesis'))
df=pd.DataFrame(rows); df.to_csv('scorecard.csv',index=False); print(df.T.to_string())

# ---------- Hybrid: GARI-24 first, Relay-BP (layered, N=2 racing) only on GARI-24 failures, p=0.005, 10k shots
A=O+'accuracy-frontier-step18/results/'
g24=pd.read_csv(A+'gari_k24_10k.csv'); g24['iterations']=np.where(g24.converged==1,g24.iterations,400); lay=pd.read_csv(A+'layered_on_gari24_fails_10k.csv')
resc=lay.groupby('shot').apply(lambda d: pd.Series(dict(any_conv=int(d.converged.max()),
      correct=int(((d.converged==1)&(d.logical_correct==1)).any()),
      it=d[d.converged==1].iterations.min() if d.converged.max() else d.iterations.max())))
nf=len(resc); fixed=int(resc.correct.sum()); n=10000; wrong_conv=int(((g24.converged==1)&(g24.logical_correct==0)).sum())
print('converged-but-wrong',wrong_conv);print('GARI-24 fails',nf,'Relay rescues (logically correct)',fixed,'residual',nf-fixed)
for cpi,tag in [(6592,'optimistic'),(8121,'middle')]:
    cyc=g24.set_index('shot').iterations*GARI_CPI
    cyc=cyc.copy()
    for s,r in resc.iterrows(): cyc.loc[s]=400*GARI_CPI*0+ (cyc.loc[s] if False else 0) + 24*0 + r.it*cpi + (g24.set_index('shot').loc[s].iterations*GARI_CPI)
    add(f'HYBRID GARI-24 then layered Relay-BP N=2 W=256 ({tag})',0.005,n,nf-fixed+wrong_conv,cyc.values,
        dict(LUT='GARI 24 cores + Relay datapath (sum, not synthesized together)',FF='n/a',BRAM36='GARI 704x24 + Relay not estimated',DSP='n/a',resource_src='sum of parts'),
        'accuracy: measured software; Relay latency: modeled; failed GARI attempt time added serially (conservative)')
df=pd.DataFrame(rows); df.to_csv('scorecard.csv',index=False)
pd.set_option('display.width',250)
print(df[['design','physical_p','shots','logical_failures','LER','LER_lo','LER_hi','cycles_mean','cycles_median','cycles_p99','us_mean_at_274MHz','us_p99_at_274MHz']].to_string())
json.dump(dict(gari24_wrong_converged=wrong_conv,gari24_fails=nf,relay_rescues=fixed),open('hybrid_summary.json','w'))
