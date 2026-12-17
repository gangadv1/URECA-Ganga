import re,sys,collections
def parse(fn):
    secs={};cur=None
    for ln in open(fn):
        m=re.match(r"=== (.+) ===",ln)
        if m: cur=m.group(1);secs[cur]=collections.Counter();continue
        if cur is None: continue
        m=re.match(r"\s+(\d+)\s+([A-Z][A-Z0-9_]+)\s*$",ln)
        if m: secs[cur][m.group(2)]+=int(m.group(1))
    return secs
def klass(name):
    n=name.split('$')[0]
    inst=name.split('$')[-1]
    for k,lab in [("check_controller","check controller"),("variable_controller","variable controller"),("convergence_controller","convergence controller"),("relay_init","relay-init controller"),("four_bank_ram","memory fabric: RAM banks"),("response_memory","memory fabric: RAM banks"),("packed_sync_ram","memory fabric: RAM banks"),("memory_fabric","memory fabric: control/glue"),("sat18","datapath helpers"),("bias18","datapath helpers"),("round_div16","datapath helpers"),("gamma_rng","gamma RNG"),("arbiter","N=2 arbiter")]:
        if n.startswith("relay_bp_"+k) or n==k: return lab
    return "engine top glue / other"
def summarize(fn):
    s=parse(fn);agg=collections.defaultdict(collections.Counter)
    for name,c in s.items():
        if name.strip().lower().startswith("design hierarchy"): continue
        agg[klass(name)].update(c)
    return agg
def row(c):
    lut=sum(v for k,v in c.items() if k.startswith("LUT"))
    ff=sum(v for k,v in c.items() if k.startswith("FD"))
    b36=c["RAMB36E2"];b18=c["RAMB18E2"]
    return lut,ff,b36,b18,b36+b18/2,c["DSP48E2"],c["RAM32M16"]+c["RAM64M8"]
if __name__=="__main__":
    agg=summarize(sys.argv[1]);tot=[0]*7
    print("block,LUT,FF,RAMB36,RAMB18,BRAM36_equiv,DSP,LUTRAM_cells")
    for k in sorted(agg):
        r=row(agg[k]);print(k+","+",".join(str(x) for x in r));tot=[a+b for a,b in zip(tot,r)]
    print("TOTAL,"+",".join(str(x) for x in tot))
