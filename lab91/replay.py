"""Reproduce SLX91 daily-NAV archived capital allocations. Run at repo root.
No stock-level replay and no frozen protocol changes.
"""
import csv,gzip,json,math,subprocess,statistics
from pathlib import Path
s=json.loads(Path("lab91/results/multiasset.json").read_text())
def read(p):
    assert subprocess.check_output(["git","hash-object",p],text=True).strip()==s["source_blobs"][p]
    with gzip.open(p,"rt") as f:
        h,*r=list(csv.reader(f))
    d=[x[0] for x in r]
    assert d==sorted(set(d)) and len(set(h))==len(h)
    v={k:[float(x[i]) for x in r] for i,k in enumerate(h) if i}
    assert all(math.isfinite(x) and x>0 for z in v.values() for x in z)
    return d,v
bd,b=read("lab83/results/benchmark_nav.csv.gz")
d,c=read("lab55/results/nav.csv.gz")
assert len(bd)==4025 and d==bd[:len(d)] and len(d)==3775
assert d[0]=="2009-12-31" and d[-1]=="2024-12-31"
reset=[False]+[d[i][:4]!=d[i-1][:4] for i in range(1,len(d))]
assert sum(reset)==15
def metric(v):
    r=[b/a-1 for a,b in zip(v,v[1:])]
    vol=statistics.stdev(r)*math.sqrt(252)
    peak=v[0];dd=0
    for x in v:
        peak=max(peak,x);dd=min(dd,x/peak-1)
    cagr=(v[-1]/v[0])**(252/len(r))-1
    return dict(cagr=cagr,mdd=dd,vol=vol,sharpe=statistics.mean(r)*252/vol,calmar=cagr/-dd)
def blend(v,w,bp):
    cap=[x*10000 for x in w];out=[10000.];fees=0.
    for i in range(1,len(d)):
        cap=[x*z[i]/z[i-1] for x,z in zip(cap,v)]
        if reset[i]:
            total=sum(cap);fee=bp/10000*sum(abs(x-total*y) for x,y in zip(cap,w))
            fees+=fee;cap=[y*(total-fee) for y in w]
        out.append(sum(cap))
    return out,fees
def prev(y):return next(i for i,x in enumerate(d) if x>=f"{y}-01-01")-1
periods=dict(full=(0,len(d)-1),early=(0,prev(2017)),late=(prev(2017),len(d)-1),pre2024=(0,prev(2024)))
spec={"core":[1,0,0],"SPY20":[.8,.2,0],"cashmix20":[.8,0,.2],"bondmix20":[.8,0,.2],"goldmix20":[.8,0,.2],"halfmix20":[.8,0,.2],"SPY10_goldmix10":[.8,.1,.1]}
sat={"cashmix20":"cash","bondmix20":"bond","goldmix20":"gold","halfmix20":"half","SPY10_goldmix10":"gold"}
navs={}
assert len(s["rows"])==42
for r in s["rows"]:
    sc,mode,k=r["scenario"],r["mode"],r["arm"]
    bp=30 if sc=="cost30" else 10
    core=b[f"RSI70_candidate_missing_defer__{mode}__{sc}"]
    v,fee=blend([core,b[f"SPY__{sc}"],c[sat.get(k,"cash")+str(bp)]],spec[k],bp)
    assert r["weights"]==spec[k]
    assert math.isclose(fee,r["transfer_fee"],rel_tol=1e-10,abs_tol=1e-9)
    for p,(i,j) in periods.items():
        for key,x in metric(v[i:j+1]).items():
            assert math.isclose(x,r["periods"][p][key],rel_tol=1e-10,abs_tol=1e-10),(mode,sc,k,p,key)
    if k=="core":
        assert all(abs(x/10000-y/core[0])<1e-9 for x,y in zip(v,core))
    navs[mode,sc,k]=v
for r in s["comparisons"]:
    k=(r["mode"],r["scenario"])
    v,u=navs[k+(r["arm"],)],navs[k+("SPY20",)]
    start=0;annual=[]
    for i in range(1,len(d)):
        if i==len(d)-1 or reset[i+1]:
            annual.append((int(d[i][:4]),math.log(v[i]/v[start])-math.log(u[i]/u[start])));start=i
    for (y,x),z in zip(annual,r["annual"]):
        assert y==z["year"] and math.isclose(x,z["log_relative"],abs_tol=1e-10)
    a=sorted(x for _,x in annual)
    assert math.isclose(statistics.mean(a[:-2]),r["drop_best2_log_mean"],abs_tol=1e-10)
print("SLX91 archive NAV parity PASS")
