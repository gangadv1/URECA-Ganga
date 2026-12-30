import os,sys,numpy as np,pandas as pd,json,time
from multiprocessing import Pool
W=os.environ['GARI_WORK_DIR']; os.chdir(os.path.join(W,'gari_p'))  # folder holding pkg_*/ and out/
sys.path.insert(0,os.environ.get('GARI_ADAPTER_DIR','results/gari-same-stim-adapter'))
PK={'001':('pkg_001_10k','gari_pkg_001_10k_k1.csv'),'002':('pkg_002_10k','gari_pkg_002_10k_k1.csv'),'003':('pkg_003_10k','gari_pkg_003_10k_k1.csv'),'004':('pkg_004_10k','gari_pkg_004_10k_k1.csv'),'005':('pkg_005_10k','gari_pkg_005_10k_k1.csv')}
NSH=300
def work(p):
    import gari_adapter as G
    pkg,csv=PK[p]; a=G.GariSameStimAdapter(); dd=a._data
    with np.load(f'{pkg}/faults.npz') as d: PROB=d['probabilities'].copy()
    with np.load(f'{pkg}/circuit_samples.npz') as d: SYN,LOG=d['detectors'],d['observables']
    pr=np.full(dd['llr'].shape[0],0.5); nx,nz=a.nx,a.nz; k=nx+nz; o2c=dd['official_to_canonical']
    pr[k:k+nx]=PROB[o2c[dd['pure_A']]]; pr[k+nx:2*k]=PROB[o2c[dd['pure_B']]]; pr[2*k:]=PROB[o2c[dd['mixed_Y']]]
    a._data=dict(dd); a._data['llr']=np.log((1-pr)/pr)
    ref=pd.read_csv(f'out/{csv}').set_index('shot')
    n_assert=n_err=n_agree=n_conv=n_full=0; dis=[]
    for i in range(NSH):
        try: r=a.decode(SYN[i])
        except RuntimeError: n_err+=1; continue
        n_assert+=1; conv=int(r.native_converged); n_conv+=conv; n_full+=int(r.full_syndrome_valid)
        ok=int(conv and np.array_equal(r.predicted_observables,LOG[i]))
        if ok==int(ref.loc[i,'logical_correct']) and conv==int(ref.loc[i,'converged']): n_agree+=1
        else: dis.append(i)
    return p,dict(shots=NSH,assertion_passed=n_assert,assertion_failed=n_err,converged=n_conv,agrees_with_saved_csv=n_agree,disagree_shots=dis[:10],full_syndrome_valid=n_full)
if __name__=='__main__':
    t=time.time()
    with Pool(5) as pool: out=dict(pool.map(work,list(PK)))
    out['seconds']=round(time.time()-t)
    json.dump(out,open(os.path.join(W,'gari_decode_assertion_check.json'),'w'),indent=1)
    print(json.dumps(out,indent=1))
