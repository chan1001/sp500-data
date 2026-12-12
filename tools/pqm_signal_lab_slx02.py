"""SLX02: fixed common-gate attribution; seen-sample only, no live changes.
Reuse SLX01 selection construction, historical target fixture, accounting.
For six non-champion models compare original targets with common frozen
SPY market risk on/off execution flag. No stock/portfolio-specific overlays
for either arm. Rebalance only original cadence or gate target changes.
Three cost/missing-quote scenarios; paired daily paths, subperiods, trade counts.
"""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_sl04b3b4 import replay,metric,bootstrap,selftest
from pqm_signal_lab_slx01 import build
MODELS=("spy","annual6","monthly20","multihorizon30","absolute50","rebound")
SCENARIOS=(("primary",10,1.),("cost30",30,1.),("recovery0",10,0.))
PERIODS={"full":("2000-01-01","2025-12-31"),"early":("2000-01-01","2009-12-31"),"mid":("2010-01-01","2019-12-31"),"recent":("2020-01-01","2025-12-31")}
def apply_gate(w,g):
    assert len(w)==len(g) and g.dtype==bool
    return w*g[:,None]
def test():
    selftest()
    w=np.array([[0.,0.],[.5,.5],[.5,.5],[1.,0.]])
    g=np.array([False,True,False,True])
    np.testing.assert_array_equal(apply_gate(w,g),[[0,0],[.5,.5],[0,0],[1,0]])
    p=np.array([[10.,10.],[10.,10.],[20.,10.],[20.,10.]])
    nav,_=replay(p,apply_gate(w,g),np.zeros(4,bool),0,1.)
    np.testing.assert_allclose(nav,[10000,10000,15000,15000])
def main():
    a=argparse.ArgumentParser()
    for k in ("root","bridge","targets","out"):a.add_argument("--"+k)
    a.add_argument("--selftest",action="store_true");a=a.parse_args()
    test()
    if a.selftest:return
    dates,names,px,spy,m,hashes=load(a.root);f,meta=load_bridge(a.bridge);t,tm=decode_targets(a.targets,a.bridge)
    start=dates.get_loc(pd.Timestamp("1999-12-31"));ds=dates[start:]
    assert len(ds)==6540 and np.array_equal(ds.to_numpy(dtype="datetime64[ns]"),f.index.to_numpy(dtype="datetime64[ns]"))
    g=f.execution.to_numpy()>0
    np.testing.assert_array_equal(g[1:],f.signal.to_numpy()[:-1]>0)
    w,force,coverage=build(dates,names,px,spy,m,ds,start)
    for k in list(w):
        if k not in MODELS:del w[k]
    ix={k:i for i,k in enumerate(names)}
    champ=np.zeros((len(ds),len(names)))
    for r in t.itertuples(index=False):champ[ds.get_loc(pd.Timestamp(r.date))+1,ix[r.ticker]]=r.w
    np.testing.assert_allclose(champ[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],atol=1e-12,rtol=0)
    months=ds.to_period("M");last=np.r_[months[1:]!=months[:-1],True]
    force["champion"]=np.r_[False,last[:-1]&(ds.month[:-1]==12)]
    w["champion"]=champ;del champ
    curves={};metrics=[];pairs=[]
    for k in (*MODELS,"champion"):
        z=w.pop(k);active=z.any(axis=0);z=z[:,active];p=px[start:,active]
        for arm in (("original",) if k=="champion" else ("original","gate")):
            v=apply_gate(z,g) if arm=="gate" else z
            assert np.all(v>=0) and np.max(v.sum(axis=1))<=1+1e-12
            if arm=="gate":assert np.all(v[~g]==0)
            for tag,bp,rec in SCENARIOS:
                nav,st=replay(p,v,force[k]&(v.sum(axis=1)>0),bp,rec)
                curves[k,arm,tag]=nav
                row=dict(model=k,arm=arm,scenario=tag,**st,periods={},mean_target=float(v.sum(axis=1).mean()))
                for label,(lo,hi) in PERIODS.items():
                    l=max(0,ds.searchsorted(pd.Timestamp(lo))-1);r=ds.searchsorted(pd.Timestamp(hi),side="right")
                    row["periods"][label]=metric(nav[l:r],spy[start+l:start+r],ds[l:r])
                metrics.append(row)
        print("SLX02_MODEL",k,flush=True)
    # Pair each model with its own original and the gate-matched SPY control.
    for k in MODELS:
        for control,arm in ((k,"original"),("spy","gate"),("champion","original")):
            if k==control and arm=="gate":continue
            for tag,_,_ in SCENARIOS:
                v=pd.Series(np.log(curves[k,"gate",tag]/curves[control,arm,tag]),index=ds)
                d=v.diff().dropna();by=d.groupby(d.index.year).sum()
                pairs.append(dict(model=k,control=control,control_arm=arm,scenario=tag,
                    annual_log=float(d.mean()*252),positive_years=int((by>0).sum()),years=len(by),
                    bootstrap=bootstrap(v.resample("ME").last().diff().dropna()) if tag=="primary" else []))
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    pd.DataFrame({"__".join(k):v for k,v in curves.items()},index=ds).to_csv(out/"slx02_nav.csv.gz",compression="gzip")
    result=dict(status="SEEN_SAMPLE_COMMON_GATE_ATTRIBUTION",hashes=hashes,fixture_sha=meta["summary"]["fixture_sha256"],
        gate_days=int(g.sum()),gate_fraction=float(g.mean()),coverage_min=float(min(x["n"]/x["members"] for x in coverage)),
        metrics=metrics,pairs=pairs,limits=["Frozen market on/off gate collapsed from LOCK state; no stock MA or portfolio vol overlays for challengers. Not independent out-of-sample.",
        "Original selection and scheduled rebalances identical to SLX01; gate changes can add trades. Cash zero, T+1 close.",
        "Missing-held quote immediate hypothetical 100% or zero recovery; no actual delisting proceeds.",
        "Champion is historical requested target replay proxy, no RSI70. All samples already seen."])
    (out/"slx02.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX02_RESULT "+json.dumps(result,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
