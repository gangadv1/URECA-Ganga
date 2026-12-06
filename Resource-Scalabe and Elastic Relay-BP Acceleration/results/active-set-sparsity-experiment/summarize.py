import pandas as pd, glob, sys
base=pd.read_csv('../layered-relay-bp-heldout-check/out/heldout_layered.csv'); base=base[base.engine==0]
for f in sorted(glob.glob(sys.argv[1]), key=lambda x:int(x.split('delta')[1][:-4])):
    d=pd.read_csv(f); m=d.merge(base[['seed_index','shot','iterations','converged','logical_correct']],on=['seed_index','shot'],suffixes=('','_base'))
    full=(m.iterations_base*m.nnz)
    same=(m.iterations==m.iterations_base).mean()
    easy=m.iterations_base<=25
    print(f.split('/')[-1],'n',len(m),'| iters identical to base:',round(same,3),'| conv',round(m.converged.mean(),3),'logical ok',round(m.logical_correct.mean(),3),
      '| work ratio all',round(m.processed_edges.sum()/full.sum(),3),'easy(<=25 it)',round(m.processed_edges[easy].sum()/full[easy].sum(),3),'hard',round(m.processed_edges[~easy].sum()/full[~easy].sum(),3))
