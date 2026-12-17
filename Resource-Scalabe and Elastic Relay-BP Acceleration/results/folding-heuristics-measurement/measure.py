import numpy as np, scipy.sparse as sp, sys, json
P="graphs/generated/%s/edge_lists.npz"  # run from the project directory
def graph(g):
    e=np.load(P%g)['detector_edges']
    n=e[:,0].max()+1;m=e[:,1].max()+1
    H=sp.csr_matrix((np.ones(len(e),dtype=np.int8),(e[:,0],e[:,1])),shape=(n,m))
    A=(H@H.T).tocsr();A.setdiag(0);A.eliminate_zeros();A.data[:]=1
    return H,A.astype(np.int32)
def greedy(A,rule,seed=0):
    n=A.shape[0];alive=np.ones(n,bool);deg=np.diff(A.indptr).astype(np.int64);I=[]
    rng=np.random.default_rng(seed);order=rng.permutation(n);pos=0
    while alive.any():
        if rule=="min": v=np.where(alive,deg,10**9).argmin()
        elif rule=="max": v=np.where(alive,deg,-1).argmax()
        else:
            while not alive[order[pos]]: pos+=1
            v=order[pos]
        I.append(int(v))
        rem=np.concatenate([[v],A.indices[A.indptr[v]:A.indptr[v+1]]]);rem=rem[alive[rem]]
        alive[rem]=False
        # update degrees of alive nodes: subtract edges to removed nodes
        sub=np.asarray(A[rem].sum(axis=0)).ravel();deg-=sub
    return I
out={}
for g,name in [("_bb18_test","[[18,..]]"),("_bb72_test","[[72,12,6]]"),("_bb144_regression_test","Gross [[144,12,12]]")]:
    H,A=graph(g);n=A.shape[0];checks=H.shape[1]
    vdeg=np.diff(H.indptr);ub=checks//vdeg.min()
    d=np.diff(A.indptr)
    r={"n_variables":int(n),"checks":int(checks),"max_deg":int(d.max()),"mean_deg":float(d.mean()),
       "guarantee_nhood_n_over_(d+1)":float(n/(d.max()+1)),"upper_bound_indep_set":int(ub)}
    for rule in ["min","max","arb"]:
        I=greedy(A,rule);
        # verify independence
        s=np.zeros(n,bool);s[I]=True
        assert A[I][:,I].nnz==0
        r[rule]=len(I)
    out[name]=r;print(name,r,flush=True)
json.dump(out,open("indep_set_measure.json","w"),indent=1)
