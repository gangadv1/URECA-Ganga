import random
random.seed(7)
MW,LW=18,22; MM=(1<<(MW-1))-1; LM=(1<<(LW-1))-1; ALPHA=28
def clip(x,a): return max(-a,min(a,x))
def ref(L,mu,synd):
    d=len(L); ss=-1 if synd else 1
    x=[clip(L[k]-mu[k],MM) for k in range(d)]
    a=[abs(v) for v in x]; mn=1<<60;sec=1<<60;mi=-1;neg=0
    for k in range(d):
        if x[k]<0: neg+=1
        if a[k]<mn: sec=mn;mn=a[k];mi=k
        elif a[k]<sec: sec=a[k]
    newmu=[];newL=[]
    for k in range(d):
        n_other=neg-(1 if x[k]<0 else 0); sg=-ss if (n_other&1) else ss
        out=sec if k==mi else mn; out=(out*ALPHA+16)>>5; new=clip(sg*out,MM)
        newmu.append(new); newL.append(clip(L[k]-mu[k]+new,LM))
    return newmu,newL
with open('vectors.txt','w') as f:
    n=0
    for t in range(400):
        d=random.choice([2,3,5,16,17,31,33,48,50,64]); synd=random.randint(0,1)
        sc=random.choice([30,300,5000,200000])
        L=[clip(int(random.gauss(0,sc)),LM) for _ in range(d)]
        mu=[clip(int(random.gauss(0,sc/3)),MM) for _ in range(d)]
        if t%7==0: L[0]=LM; mu[0]=-MM       # saturation corners
        if t%11==0: L[1]=L[0]; mu[1]=mu[0]  # tie
        nm,nl=ref(L,mu,synd)
        f.write(f"{d} {synd} "+" ".join(map(str,L))+" "+" ".join(map(str,mu))+" "+" ".join(map(str,nm))+" "+" ".join(map(str,nl))+"\n"); n+=1
print(n)
