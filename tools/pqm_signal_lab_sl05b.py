"""SL05B/C fixed exposure redistribution and trading-frequency controls.
Daily5 signal unchanged. Primary: transfer up to half weak target to other
existing holdings with known data, above MA150, no current dual weakness,
at maximum original target weight (exclude lower-weight names).
Receiver increase limited to 25% of own base weight and absolute 25% NAV;
never increase a name already at/above absolute cap. If room insufficient,
reduce donor cut proportionally: target stock exposure exactly unchanged.
Weekly version updates donor/receiver flags at last exchange session of week,
holds until next weekly update; original base risk target still changes daily.
Matched rebalance control rebalances base on every candidate target-change day.
Research proxy only, not preservation of original individual risk caps.
"""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_sl04b3b4 import replay,metric,bootstrap,selftest
from pqm_signal_lab_sl05a import conditions,overlays

def allocate(b,donor,receiver):
    donor=donor&(b>0)
    receiver=receiver&~donor&(b>0)&np.isclose(b,b.max(),rtol=0,atol=1e-12)
    give=.5*b*donor
    room=np.minimum(.25*b,np.maximum(.25-b,0))*receiver
    amount=min(give.sum(),room.sum())
    if amount<=1e-14:return b.copy()
    z=b-give*(amount/give.sum())+room*(amount/room.sum())
    assert abs(z.sum()-b.sum())<1e-12 and (z>=-1e-12).all()
    assert (z<=b+room+1e-12).all() and (z>=b-give-1e-12).all()
    return z

def weights(p,spy,start,ds,base,normal):
    weak,known=conditions(p,spy)
    ma=pd.DataFrame(p).rolling(150,min_periods=150).mean().to_numpy()
    conf=pd.DataFrame(weak.astype(int)).rolling(5,min_periods=5).sum().eq(5).to_numpy()
    receive=known&(p>ma)&~weak
    week=ds.to_period("W-FRI");last=np.r_[week[1:]!=week[:-1],True]
    out={"base":base.copy(),"cash_daily5":overlays(p,spy,start,ds,base,normal)[0]["daily5"]}
    for tag in ("daily","weekly"):
        w=base.copy();d=np.zeros(p.shape[1],bool);r=d.copy()
        for i in range(len(ds)-1):
            j=start+i
            if tag=="daily" or last[i]:d=conf[j].copy();r=receive[j].copy()
            if normal[i+1]:w[i+1]=allocate(base[i+1],d,r)
        assert np.allclose(w.sum(axis=1),base.sum(axis=1),rtol=0,atol=1e-12)
        assert np.array_equal(w[~normal],base[~normal])
        out[tag]=w
        out[tag+"_rebalance"]=base.copy()
    return out,known

def rebalance(w):
    return np.r_[False,(np.abs(w[1:]-w[:-1])>1e-11).any(axis=1)]

def main():
    p=argparse.ArgumentParser();p.add_argument("--root");p.add_argument("--bridge");p.add_argument("--targets");p.add_argument("--out");p.add_argument("--selftest",action="store_true");a=p.parse_args()
    selftest()
    if a.selftest:
        pp=np.tile(np.arange(1.,201.)[:,None],(1,2));pp[:,1]=np.linspace(1,4,200)
        w,k=conditions(pp,np.arange(1.,201.));assert w.shape==k.shape and not k[:149].any()
        b=np.array([.1,.1,.1,.1,.1,.1]);d=np.array([1,0,0,0,0,0],bool);z=allocate(b,d,~d);np.testing.assert_allclose(z,[.05,.11,.11,.11,.11,.11]);np.testing.assert_array_equal(allocate(b,d,np.zeros(6,bool)),b);b=np.array([.2,.1]);np.testing.assert_array_equal(allocate(b,np.array([1,0],bool),np.array([0,1],bool)),b);print("PASS signal warmup, capped allocation, no eligible recipient");return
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
    w,known=weights(p,spy,start,ds,base,normal)
    # Full signal prefix test: perturb future prices for a real mid-history cut.
    cut=ds.get_loc(pd.Timestamp("2019-06-28"));q=p.copy();q[start+cut+1:]*=1.5
    sp=spy.copy();sp[start+cut+1:]*=.7
    shadow,_=weights(q,sp,start,ds,base,normal)
    for k in w:np.testing.assert_array_equal(w[k][:cut+2],shadow[k][:cut+2])
    periods={"full":("2000-01-01","2025-12-31"),"early":("2000-01-01","2009-12-31"),"mid":("2010-01-01","2019-12-31"),"recent":("2020-01-01","2025-12-31")}
    metrics=[];pairs=[];curves={};effects=[]
    for k,z in w.items():
        reduced=(base-z)>1e-12;days=reduced.any(axis=1)
        effects.append(dict(model=k,cut_days=int(days.sum()),cut_stock_days=int(reduced.sum()),avg_requested=float(z.sum(axis=1).mean()),normal_days=int(normal.sum()),cut_starts=int((reduced & ~np.vstack([np.zeros((1,len(tick)),bool),reduced[:-1]])).sum()),mean_transfer=float(np.maximum(base-z,0).sum(axis=1).mean()),max_requested_weight=float(z.max()),avg_requested_hhi=float((z*z).sum(axis=1).mean()),target_change_days=int(rebalance(z).sum())))
    for tag,bp,rec in (("primary",10,1.),("cost30",30,1.),("recovery0",10,0.)):
        for k,z in w.items():
            extra=rebalance(w[k.removesuffix("_rebalance")]) if k.endswith("_rebalance") else np.zeros(len(ds),bool)
            nav,st=replay(p[start:],z,(force|extra)&(z.sum(axis=1)>0),bp,rec)
            curves[k,tag]=nav
            row=dict(model=k,scenario=tag,**st,periods={})
            for label,(lo,hi) in periods.items():
                l=max(0,ds.searchsorted(pd.Timestamp(lo))-1);r=ds.searchsorted(pd.Timestamp(hi),side="right")
                row["periods"][label]=metric(nav[l:r],spy[start+l:start+r],ds[l:r])
            metrics.append(row)
        for k in ("daily","weekly","cash_daily5"):
            for control in (("base",k+"_rebalance") if k!="cash_daily5" else ("base",)):
                z=pd.Series(np.log(curves[k,tag]/curves[control,tag]),index=ds)
                d=z.diff().dropna();by=d.groupby(d.index.year).sum();m=z.resample("ME").last().diff().dropna()
                pairs.append(dict(model=k,control=control,scenario=tag,annual_log=float(d.mean()*252),positive_years=int((by>0).sum()),years=len(by),bootstrap=bootstrap(m) if tag=="primary" else [],annual={str(y):float(v) for y,v in by.items()}))
    # Descriptive fixture difference, not exact replay parity claim.
    result=dict(status="EXPLORATORY_SEEN_SAMPLE",metrics=metrics,pairs=pairs,effects=effects,missing_tickers=missing,requested_rows=len(t),normal_days=int(normal.sum()),known_requested_fraction=float((known[start:-1]&(base[1:]>0)).sum()/(base[1:]>0).sum()),fixture_sha=meta["summary"]["fixture_sha256"],hashes=hashes,limits=["Exact frozen requested target weights, not certified R35 NAV. Same zero cash and missing recovery proxies as SL05A.","Equal total requested exposure, not realized exposure. Receiver uplift capped at 25% of base and absolute 25% NAV; no uplift if already above cap. Existing original stock weight ceilings are not guaranteed.","Recipients must be top base weight, known and above MA150 and not dual weak at signal refresh. Weekly flags persist between checks. Insufficient capacity scales donor cuts; no cash released.","Matched rebalance control forces base rebalance on candidate target-change dates; does not match transaction amounts. No replacements. Seen sample, no OOS."] )
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    pd.DataFrame({f"{k}_{tag}":v for (k,tag),v in curves.items()},index=ds).to_csv(out/"sl05b_nav.csv.gz",compression="gzip")
    (out/"sl05b.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SL05B_RESULT "+json.dumps(result,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
