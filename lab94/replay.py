"""SLX92–94 archive-level reproduction; run from repository root.
Independent Python port; not executed during JS research session."""
import csv,gzip,json,math,statistics as st,subprocess
from pathlib import Path
def readjson(p):return json.loads(Path(p).read_text())
a=readjson("lab92/results/fixed.json")
b=readjson("lab93/results/risk.json")
c=readjson("lab94/results/tails.json")
def read(p):
    assert subprocess.check_output(["git","hash-object",p],text=True).strip()==a["meta"]["source_blobs"][p]
    with gzip.open(p,"rt") as f:h,*rows=list(csv.reader(f))
    d=[r[0] for r in rows]
    assert d==sorted(set(d)) and len(h)==len(set(h))
    z={k:[float(r[i]) for r in rows] for i,k in enumerate(h) if i}
    assert all(math.isfinite(v) and v>0 for r in z.values() for v in r)
    return d,z
d,core=read("lab83/results/benchmark_nav.csv.gz")
d2,s=read("lab24/results/path_6/nav.csv.gz")
assert d==d2 and len(d)==4025
reset=[False]+[x[:4]!=y[:4] for x,y in zip(d[1:],d)]
assert sum(reset)==16
def ret(v):return [y/x-1 for x,y in zip(v,v[1:])]
def metric(v):
    r=ret(v);vol=st.stdev(r)*math.sqrt(252)
    peak=v[0];dd=0;pi=pa=tr=0
    for i,x in enumerate(v):
        if x>peak:peak=x;pi=i
        if x/peak-1<dd:dd=x/peak-1;pa=pi;tr=i
    cg=(v[-1]/v[0])**(252/len(r))-1
    return dict(cagr=cg,mdd=dd,vol=vol,sharpe=st.mean(r)*252/vol,calmar=cg/-dd,peakAt=pa,trough=tr)
def close(x,y):assert math.isclose(x,y,rel_tol=1e-9,abs_tol=1e-10),(x,y)
def prev(y):return next(i for i,x in enumerate(d) if x>=f"{y}-01-01")-1
periods=dict(full=(0,len(d)-1),early=(0,prev(2018)),late=(prev(2018),len(d)-1),pre2024=(0,prev(2024)))
fixed=dict(core=[1,0,0,0,0],SPY20=[.8,.2,0,0,0],raw20=[.8,0,.2,0,0],dual20=[.8,0,0,.2,0],path20=[.8,0,0,0,.2],equal3=[.8,0,.2/3,.2/3,.2/3],invvol3=[.8,0,.2/3,.2/3,.2/3])
def blend(v,k,bp):
    rets=[ret(x) for x in v]
    w=fixed[k][:];cap=[x*10000 for x in w];out=[10000.];fees=0.
    parts=[[] for _ in range(6)];wts=[];weights=[dict(year=2010,weights=w[:])]
    for i in range(1,len(d)):
        total=sum(cap);old=[x/total for x in cap];wts.append(old)
        for j in range(5):parts[j].append(old[j]*rets[j][i-1])
        cap=[x*(1+r[i-1]) for x,r in zip(cap,rets)]
        fee=0.
        if reset[i]:
            y=int(d[i][:4])
            if k=="invvol3" and y>2010:
                ix=next(j for j,x in enumerate(d) if x>=f"{y-1}-01-01")
                vol=[st.stdev(r[ix-1:i-1]) for r in rets[2:]]
                assert all(x>0 for x in vol)
                inv=[1/x for x in vol];w=[.8,0]+[.2*x/sum(inv) for x in inv]
                weights.append(dict(year=y,weights=w[:],prior_vol=[x*math.sqrt(252) for x in vol]))
            gross=sum(cap);fee=bp/10000*sum(abs(x-gross*y) for x,y in zip(cap,w))
            fees+=fee;cap=[y*(gross-fee) for y in w]
        parts[5].append(-fee/total);out.append(sum(cap))
    r=ret(out);var=st.variance(r)
    shares=[st.covariance(x,r)/var for x in parts]
    assert abs(sum(shares)-1)<1e-9
    assert max(abs(x-sum(p[i] for p in parts)) for i,x in enumerate(r))<1e-12
    return out,fees,shares,[st.mean(x) for x in zip(*wts)],weights,rets
nav={}
rows=a["rows"]+[r for r in b["rows"] if r["arm"]=="invvol3"]
assert len(rows)==42
for r in rows:
    mode,sc,k=r["mode"],r["scenario"],r["arm"]
    key=(mode,sc,k)
    v=[core[f"RSI70_candidate_missing_defer__{mode}__{sc}"],core[f"SPY__{sc}"]]+[s[f"{x}__{sc}"] for x in ("raw","dual_res","path_quality")]
    assert max(abs(x/v[1][0]-y/s[f"SPY__{sc}"][0]) for x,y in zip(v[1],s[f"SPY__{sc}"]))<1e-8
    z,fee,shares,capital,weights,rets=blend(v,k,30 if sc=="cost30" else 10)
    nav[key]=z;close(fee,r["fees"])
    for p,(i,j) in periods.items():
        for name,x in metric(z[i:j+1]).items():close(x,r["periods"][p][name])
    rr=next(t for t in b["risk"] if (t["mode"],t["scenario"],t["arm"])==key)
    for x,y in zip(shares,rr["variance_share"]):close(x,y)
    for x,y in zip(capital,rr["mean_capital"]):close(x,y)
    for x,y in zip(rets[1:],rr["correlations"]):close(st.correlation(rets[0],x),y)
    assert len(weights)==len(rr["weights"])
    for x,y in zip(weights,rr["weights"]):
        assert x["year"]==y["year"]
        for i,j in zip(x["weights"],y["weights"]):close(i,j)
for t in c["tails"]:
    key=(t["mode"],t["scenario"]);v=nav[key+(t["arm"],)];co=nav[key+("core",)];sp=nav[key+("SPY20",)]
    r,cr,sr=ret(v),ret(co),ret(sp)
    neg=[i for i,x in enumerate(cr) if x<0];worst=sorted(range(len(cr)),key=lambda i:cr[i])[:math.ceil(len(cr)*.05)]
    assert len(neg)==t["negative_days"] and len(worst)==t["worst5_days"]
    close(st.mean(r[i] for i in neg),t["mean_negative_day_return"])
    close(st.mean(r[i] for i in worst),t["mean_worst5_return"])
    close(st.mean(sr[i] for i in worst),t["spy20_mean_worst5"])
    m=metric(co);i,j=m["peakAt"],m["trough"]
    assert [d[i],d[j]]==t["core_drawdown_window"]
    close(v[j]/v[i]-1,t["return_in_core_drawdown"])
    start=0;yr=[]
    for i in range(1,len(d)):
        if i==len(d)-1 or reset[i+1]:
            yr.append(math.log(v[i]/v[start])-math.log(sp[i]/sp[start]));start=i
    for x,y in zip(yr,t["annual"]):close(x,y["log_relative"])
    close(st.mean(sorted(yr)[:-2]),t["drop2"])
print("SLX92–94 archive reproduction PASS")
