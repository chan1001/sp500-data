"""SLX01 architecture tournament, seen-sample screen, NOT live strategy.
Fixed candidate families before run; no optimizing lookbacks or selecting best.
Long-only, no leverage, PIT SP500 membership; 253 complete closes common pool.
T-close signals, T+1 close, cash zero, monthly rebalances unless noted.
Champion is exact frozen requested weights replay proxy, not RSI70 or certified NAV.
Missing quotes scenario 100%/0% recovery at prior mark, not actual legal proceeds.
"""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_sl04b3b4 import replay,metric,bootstrap,selftest

MODELS=("spy","spy_trend","annual6","monthly20","quarterly20","stagger20","multihorizon30","high52_30","absolute50","trend_momentum20","core_satellite","rebound","champion")
def build(dates,names,px,spy,m,ds,start):
    c=len(names);sp=names.index("SPY");eye=np.zeros(c);eye[sp]=1.
    idx={pd.Timestamp(t):g.col_id.to_numpy(int) for t,g in m.groupby("date")}
    states={k:np.zeros(c) for k in MODELS if k!="champion"}
    states["spy"]=eye.copy()
    rows={k:[] for k in states};coverage=[];sleeves=[]
    months=ds.to_period("M");last=np.r_[months[1:]!=months[:-1],True]
    force={k:np.zeros(len(ds),bool) for k in states}
    for k in states:rows[k].append(np.zeros(c))
    def take(cols,s,n):
        j=np.lexsort((cols,-s))[:n]
        w=np.zeros(c);w[cols[j]]=1/n
        return w
    for i,t in enumerate(ds[:-1]):
        if last[i]:
            j=start+i;cols=idx[t];block=px[j-252:j+1,cols];ok=np.isfinite(block).all(axis=0)
            cols=cols[ok];p=block[:,ok];assert len(cols)>=100
            coverage.append(dict(date=str(t.date()),n=len(cols),members=len(ok)))
            raw=p[-1]/p[0]-1
            r12skip=p[-22]/p[0]-1
            r6=p[-1]/p[-127]-1;r3=p[-1]/p[-64]-1
            r1=p[-1]/p[-22]-1
            rank=lambda z:pd.Series(z).rank(method="average",pct=True).to_numpy()
            multi=(rank(raw)+rank(r6)+rank(r3))/3
            vote=sum(float(spy[j]>spy[j-h]) for h in (63,126,252))/3
            mo=take(cols,r12skip,20)
            if t.month==12:states["annual6"]=take(cols,raw,6);force["annual6"][i+1]=True
            if t.month%3==0:states["quarterly20"]=mo.copy();force["quarterly20"][i+1]=True
            if not sleeves:sleeves=[mo.copy() for _ in range(3)]
            sleeves[t.month%3]=mo.copy()
            states["stagger20"]=sum(sleeves)/3
            states["spy_trend"]=eye*vote
            states["monthly20"]=mo
            states["multihorizon30"]=take(cols,multi,30)
            states["high52_30"]=take(cols,p[-1]/np.max(p,axis=0),30)
            keep=(raw>0)&(r6>0)&(r3>0)
            states["absolute50"]=take(cols[keep],multi[keep],50)
            states["trend_momentum20"]=mo*vote
            states["core_satellite"]=eye*.5+mo*vote*.5
            # Non-momentum challenger: when broad 6m down but 1m rebound,
            # hold the prior 6m laggards with positive 1m price return; else SPY.
            z=r1>0
            states["rebound"]=take(cols[z],-r6[z],30) if spy[j]<spy[j-126] and spy[j]>spy[j-21] and z.sum()>=30 else eye.copy()
            for k in states:
                if k not in ("spy","spy_trend","annual6","quarterly20","rebound"):force[k][i+1]=True
                if k=="rebound" and not np.array_equal(states[k],eye):force[k][i+1]=True
        for k in states:rows[k].append(states[k].copy())
    out={k:np.asarray(z) for k,z in rows.items()}
    for k,w in out.items():assert (w>=0).all() and (w.sum(axis=1)<=1+1e-12).all(),k
    return out,force,coverage
def main():
    a=argparse.ArgumentParser();a.add_argument("--root");a.add_argument("--bridge");a.add_argument("--targets");a.add_argument("--out");a.add_argument("--selftest",action="store_true");a=a.parse_args()
    selftest()
    if a.selftest:return
    dates,names,px,spy,m,hashes=load(a.root);f,meta=load_bridge(a.bridge);t,tm=decode_targets(a.targets,a.bridge)
    start=dates.get_loc(pd.Timestamp("1999-12-31"));ds=dates[start:]
    assert len(ds)==6540 and np.array_equal(ds.to_numpy(dtype="datetime64[ns]"),f.index.to_numpy(dtype="datetime64[ns]"))
    w,force,coverage=build(dates,names,px,spy,m,ds,start)
    champion=np.zeros((len(ds),len(names)));ix={k:i for i,k in enumerate(names)}
    for r in t.itertuples(index=False):champion[ds.get_loc(pd.Timestamp(r.date))+1,ix[r.ticker]]=r.w
    np.testing.assert_allclose(champion[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],atol=1e-12,rtol=0)
    mo=ds.to_period("M");last=np.r_[mo[1:]!=mo[:-1],True]
    force["champion"]=np.r_[False,last[:-1]&(ds.month[:-1]==12)]
    w["champion"]=champion
    # Full signal prefix perturbation on a small actual slice (not entire history).
    cut=ds.get_loc(pd.Timestamp("2003-06-30"));end=start+cut+3
    q=px[:end].copy();s=spy[:end].copy()
    u,_,_=build(dates[:end],names,q,s,m,ds[:cut+3],start)
    q[start+cut+1:]*=1.3;s[start+cut+1:]*=.8
    v,_,_=build(dates[:end],names,q,s,m,ds[:cut+3],start)
    for k in u:np.testing.assert_array_equal(u[k][:cut+2],v[k][:cut+2])
    periods={"full":("2000-01-01","2025-12-31"),"early":("2000-01-01","2009-12-31"),"mid":("2010-01-01","2019-12-31"),"recent":("2020-01-01","2025-12-31")}
    metrics=[];curves={};pairs=[]
    for k in MODELS:
        z=w.pop(k);active=z.any(axis=0);z=z[:,active];p=px[start:,active]
        for tag,bp,rec in (("primary",10,1.),("cost30",30,1.),("recovery0",10,0.)):
            nav,st=replay(p,z,force[k]&(z.sum(axis=1)>0),bp,rec)
            curves[k,tag]=nav
            row=dict(model=k,scenario=tag,**st,periods={},mean_target=float(z.sum(axis=1).mean()),mean_names=float((z>0).sum(axis=1).mean()),max_target=float(z.max()))
            for label,(lo,hi) in periods.items():
                l=max(0,ds.searchsorted(pd.Timestamp(lo))-1);r=ds.searchsorted(pd.Timestamp(hi),side="right")
                row["periods"][label]=metric(nav[l:r],spy[start+l:start+r],ds[l:r])
            metrics.append(row)
        print("MODEL_COMPLETE",k,flush=True)
    for k in MODELS:
        if k=="champion":continue
        for control in ("champion","spy"):
            if k==control:continue
            z=pd.Series(np.log(curves[k,"primary"]/curves[control,"primary"]),index=ds);d=z.diff().dropna();by=d.groupby(d.index.year).sum()
            pairs.append(dict(model=k,control=control,annual_log=float(d.mean()*252),positive_years=int((by>0).sum()),bootstrap=bootstrap(z.resample("ME").last().diff().dropna())))
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    result=dict(status="EXPLORATORY_SEEN_SAMPLE_ARCHITECTURE_SCREEN",metrics=metrics,pairs=pairs,hashes=hashes,coverage_min=float(min(x["n"]/x["members"] for x in coverage)),coverage=coverage,fixture_sha=meta["summary"]["fixture_sha256"],limits=["No fundamental, ETF multiasset or non-SP500 individual stock universe yet. All sample seen; no inferential ranking after multiple testing.","12-1 and 52-week approximate with 252/21 trading sessions; absolute50 holds cash if fewer than 50 qualify. Three sleeves initialized identically then refreshed separately each month.","SPY cash vote uses month-end price vs 63/126/252 prior closes. No cash interest. Monthly forced rebalance where specified, even if targets unchanged.","Champion is frozen target proxy, not RSI70; missing recovery scenarios are hypothetical, not legal exits. SPY includes initial simulated trading fee. No borrowing/shorting."])
    pd.DataFrame({f"{k}_{tag}":v for (k,tag),v in curves.items()},index=ds).to_csv(out/"slx01_nav.csv.gz",compression="gzip")
    (out/"slx01.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX01_RESULT "+json.dumps(result,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
