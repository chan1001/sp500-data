"""SL05A: leadership-loss overlays on frozen LOCK requested weights, research only.
Fixed primary: at month-end, if stock above daily MA150 and both 20/60-session
relative returns below SPY, halve its existing requested weight until next month.
Secondary: same signal confirmed five consecutive sessions, daily refresh.
Only normal R3a state (signal=1); no intervention in LOCK recovery basket.
Controls: uniformly reduce all requested weights to same total exposure,
distinguishing stock choice from cash timing. No new stock selection.
Same mirror, T+1 close, cash zero, annual forced rebalance, cost/recovery stresses.
Not production R35 or RSI70; not a parity-certified frozen account replay.
"""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_sl04b3b4 import replay,metric,bootstrap,selftest

def conditions(p,spy):
    p=pd.DataFrame(p);s=pd.Series(spy)
    ma=p.rolling(150,min_periods=150).mean()
    r20=p/p.shift(20)-1;r60=p/p.shift(60)-1
    weak=(r20.sub(s/s.shift(20)-1,axis=0)<0)&(r60.sub(s/s.shift(60)-1,axis=0)<0)&(p>ma)
    known=p.notna()&p.shift(20).notna()&p.shift(60).notna()&ma.notna()
    weak=weak&known
    return weak.to_numpy(),known.to_numpy()

def overlays(p,spy,start,ds,base,normal):
    weak,known=conditions(p,spy)
    conf=pd.DataFrame(weak.astype(int)).rolling(5,min_periods=5).sum().eq(5).to_numpy()
    month=ds.to_period("M");last=np.r_[month[1:]!=month[:-1],True]
    monthly=np.zeros_like(base,dtype=bool);daily=monthly.copy();state=np.zeros(base.shape[1],bool)
    for i in range(len(ds)-1):
        j=start+i
        if last[i]:state=weak[j].copy()
        monthly[i+1]=state
        daily[i+1]=conf[j]
    out={"base":base.copy()}
    for label,flag in (("monthly",monthly),("daily5",daily)):
        active=flag & normal[:,None] & (base>0)
        w=base*np.where(active,.5,1.)
        ratio=np.divide(w.sum(axis=1),base.sum(axis=1),out=np.ones(len(ds)),where=base.sum(axis=1)>0)
        uniform=base*ratio[:,None]
        assert np.allclose(uniform.sum(axis=1),w.sum(axis=1))
        assert (w<=base+1e-12).all() and np.array_equal(w[~normal],base[~normal])
        out[label]=w;out[label+"_uniform"]=uniform
    return out,known

def main():
    p=argparse.ArgumentParser();p.add_argument("--root");p.add_argument("--bridge");p.add_argument("--targets");p.add_argument("--out");p.add_argument("--selftest",action="store_true");a=p.parse_args()
    selftest()
    if a.selftest:
        pp=np.tile(np.arange(1.,201.)[:,None],(1,2));pp[:,1]=np.linspace(1,4,200)
        w,k=conditions(pp,np.arange(1.,201.));assert w.shape==k.shape and not k[:149].any()
        print("PASS signal warmup");return
    dates,names,px,spy,_,hashes=load(a.root);f,meta=load_bridge(a.bridge);t,tm=decode_targets(a.targets,a.bridge)
    start=dates.get_loc(pd.Timestamp("1999-12-31"));ds=dates[start:]
    assert len(ds)==len(f)==6540 and np.array_equal(ds.to_numpy(dtype="datetime64[ns]"),f.index.to_numpy(dtype="datetime64[ns]"))
    t["date"]=pd.to_datetime(t.date)
    tick=sorted(t.ticker.unique());ix={k:i for i,k in enumerate(names)}
    missing=[k for k in tick if k not in ix];p=np.full((len(dates),len(tick)),np.nan)
    for j,k in enumerate(tick):
        if k in ix:p[:,j]=px[:,ix[k]]
    ix2={k:i for i,k in enumerate(tick)}
    base=np.zeros((len(ds),len(tick)))
    for r in t.itertuples(index=False):
        i=ds.get_loc(r.date)+1;base[i,ix2[r.ticker]]=r.w
    np.testing.assert_allclose(base[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],atol=1e-12,rtol=0)
    normal=f.execution.to_numpy()==1
    assert np.array_equal(normal[1:],f.signal.to_numpy()[:-1]==1)
    force=np.zeros(len(ds),bool)
    month=ds.to_period("M");last=np.r_[month[1:]!=month[:-1],True]
    force[1:]=last[:-1]&(ds.month[:-1]==12)
    w,known=overlays(p,spy,start,ds,base,normal)
    # Full signal prefix test: perturb future prices for a real mid-history cut.
    cut=ds.get_loc(pd.Timestamp("2019-06-28"));q=p.copy();q[start+cut+1:]*=1.5
    sp=spy.copy();sp[start+cut+1:]*=.7
    shadow,_=overlays(q,sp,start,ds,base,normal)
    for k in w:np.testing.assert_array_equal(w[k][:cut+2],shadow[k][:cut+2])
    periods={"full":("2000-01-01","2025-12-31"),"early":("2000-01-01","2009-12-31"),"mid":("2010-01-01","2019-12-31"),"recent":("2020-01-01","2025-12-31")}
    metrics=[];pairs=[];curves={};effects=[]
    for k,z in w.items():
        reduced=(base-z)>1e-12;days=reduced.any(axis=1)
        effects.append(dict(model=k,cut_days=int(days.sum()),cut_stock_days=int(reduced.sum()),avg_requested=float(z.sum(axis=1).mean()),normal_days=int(normal.sum()),cut_starts=int((reduced & ~np.vstack([np.zeros((1,len(tick)),bool),reduced[:-1]])).sum())))
    for tag,bp,rec in (("primary",10,1.),("cost30",30,1.),("recovery0",10,0.)):
        for k,z in w.items():
            nav,st=replay(p[start:],z,force&(z.sum(axis=1)>0),bp,rec)
            curves[k,tag]=nav
            row=dict(model=k,scenario=tag,**st,periods={})
            for label,(lo,hi) in periods.items():
                l=max(0,ds.searchsorted(pd.Timestamp(lo))-1);r=ds.searchsorted(pd.Timestamp(hi),side="right")
                row["periods"][label]=metric(nav[l:r],spy[start+l:start+r],ds[l:r])
            metrics.append(row)
        for k in ("monthly","daily5"):
            for control in ("base",k+"_uniform"):
                z=pd.Series(np.log(curves[k,tag]/curves[control,tag]),index=ds)
                d=z.diff().dropna();by=d.groupby(d.index.year).sum();m=z.resample("ME").last().diff().dropna()
                pairs.append(dict(model=k,control=control,scenario=tag,annual_log=float(d.mean()*252),positive_years=int((by>0).sum()),years=len(by),bootstrap=bootstrap(m) if tag=="primary" else [],annual={str(y):float(v) for y,v in by.items()}))
    # Descriptive fixture difference, not exact replay parity claim.
    result=dict(status="EXPLORATORY_SEEN_SAMPLE",metrics=metrics,pairs=pairs,effects=effects,missing_tickers=missing,requested_rows=len(t),normal_days=int(normal.sum()),known_requested_fraction=float((known[start:-1]&(base[1:]>0)).sum()/(base[1:]>0).sum()),fixture_sha=meta["summary"]["fixture_sha256"],hashes=hashes,limits=["Exact requested target weights, not legal holdings; mirror prices and cash zero differ from fixture; no parity claim.","Uniform exposure control matches requested exposure, not realized turnover or actual exposure.","Signal requires MA150 complete history, exact 20/60 endpoints; unknown never treated weak. Month-end signal persists until next month; daily5 uses consecutive confirmation.","No replacements, only half reductions. Annual rebalances forced on December T+1, other rebalances on requested target change; all models share execution.","Missing held quote 100% or 0% recovery scenario, not settlement; no cash interest. All history seen, no OOS."])
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    pd.DataFrame({f"{k}_{tag}":v for (k,tag),v in curves.items()},index=ds).to_csv(out/"sl05a_nav.csv.gz",compression="gzip")
    (out/"sl05a.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SL05A_RESULT "+json.dumps(result,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
