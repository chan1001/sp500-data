"""SLX05A: equity diversification falsification and gold inverse-cycle stress.
Fixed before run, no fitted weights. All annual equity challengers use same
R35 aggregate requested exposure, no independent constituent gates.
G0-G5 on all seven equity arms; primary/30bps/zero recovery. Three adverse
gold paths on R35, prior 75/25 ensemble and two fixed diversification controls.
All history seen. Equity blend is target weight ensemble, not independent NAV.
"""
import argparse,json,hashlib
from pathlib import Path
import duckdb,numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_sl04b3b4 import metric,bootstrap
from pqm_signal_lab_slx03c2 import cash_series
from pqm_signal_lab_slx03e import allocate,tests
from pqm_signal_lab_slx04 import features,selftest

def broad(dates,px,m,start):
    d=dates[start:];groups={pd.Timestamp(t):g.col_id.to_numpy(int) for t,g in m.groupby("date")}
    out=np.zeros((len(d),px.shape[1]));state=np.zeros(px.shape[1])
    for i,t in enumerate(d[:-1]):
        if t.month==12 and d[i+1].year!=t.year:
            j=start+i;cols=groups[t];p=px[j-252:j+1,cols];ok=np.isfinite(p).all(axis=0);cols=cols[ok];p=p[:,ok]
            assert len(cols)>=30
            raw=p[-1]/p[0]-1;pick=cols[np.lexsort((cols,-raw))[:30]]
            state=np.zeros(px.shape[1]);state[pick]=1/30
        out[i+1]=state
    assert np.allclose(out[1:].sum(axis=1),1)
    return out

def main():
    a=argparse.ArgumentParser()
    for k in ("root","bridge","targets","out"):a.add_argument("--"+k)
    a.add_argument("--selftest",action="store_true");a=a.parse_args();selftest()
    if a.selftest:return
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    dates,names,px,spy,m,hashes=load(a.root);f,meta=load_bridge(a.bridge);t,tm=decode_targets(a.targets,a.bridge)
    ds=dates[dates>=pd.Timestamp("1999-12-31")]
    assert len(ds)==6540 and np.array_equal(ds.to_numpy(dtype="datetime64[ns]"),f.index.to_numpy(dtype="datetime64[ns]"))
    with duckdb.connect(":memory:") as c:
        c.read_parquet(str(Path(a.root)/"data/prices.parquet")).create_view("p")
        q=c.execute("""SELECT date,adj_close FROM p WHERE ticker='GLD' AND isfinite(adj_close) AND adj_close>0 AND coalesce(source,'')<>'carried-patch' ORDER BY date""").df()
    q.date=pd.to_datetime(q.date);assert q.date.is_unique
    gp=q.set_index("date").adj_close.reindex(dates).to_numpy()
    start=dates.get_loc(pd.Timestamp("2005-12-30"));d=dates[start:];assert np.isfinite(gp[start-252:]).all()
    cr,cm=cash_series(dates,out);assert cr is not None and np.isfinite(cr[start-252:]).all()
    ix={k:i for i,k in enumerate(names)}
    champ=np.zeros((len(ds),len(names)))
    for r in t.itertuples(index=False):champ[ds.get_loc(pd.Timestamp(r.date))+1,ix[r.ticker]]=r.w
    np.testing.assert_allclose(champ[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],atol=1e-12,rtol=0)
    cw=champ[ds.get_loc(d[0]):].copy();cw[0]=0;del champ
    annual,breadth,vol,monthly,cov,sel=features(dates,names,px,spy,m,start)
    assert len(sel)==20 and all(np.allclose(v[1:].sum(axis=1),1) for v in annual.values())

    exp=cw.sum(axis=1);sp=np.zeros_like(cw);sp[:,ix["SPY"]]=exp
    eq={"R35":cw,"cash75":.75*cw,"index25":.75*cw+.25*sp,
        "raw25":.75*cw+.25*annual["raw"]*exp[:,None],
        "raw6m25":.75*cw+.25*annual["raw6m"]*exp[:,None],
        "ensemble":.75*cw+.25*annual["blend"]*exp[:,None],
        "broad30_25":.75*cw+.25*broad(dates,px,m,start)*exp[:,None]}
    for k,z in eq.items():
        np.testing.assert_allclose(z.sum(axis=1),exp*(.75 if k=="cash75" else 1),atol=1e-12)
    del annual
    zero=np.zeros(len(d));one=np.r_[0.,np.ones(len(d)-1)]
    gold={"G0":(1,0,zero,1),"G1":(.9,.1,zero,.1),"G2":(1,0,.5*one,.2),
          "G3":(.95,.05,.25*one,.2),"G4":(1,0,.5*one,1),"G5":(.9,.1,.25*one,.2)}
    force=monthly & np.r_[False,d.month[:-1]==12]
    n=len(d)-1;real=float((gp[-1]/gp[start])**(252/n)-1)
    paths={"actual":gp[start:]}
    for lab,target in (("flat",0.),("bear_drift",-.042691890473025795)):
        p=gp[start:]*np.exp((np.log1p(target)-np.log1p(real))/252*np.arange(len(d)))
        assert abs((p[-1]/p[0])**(252/n)-1-target)<1e-10
        paths[lab]=p
    h=pd.read_csv(Path(__file__).resolve().parents[1]/"evidence/inputs/pink_sheet_gold_monthly_1971_2025.csv").set_index("Date").Price.loc["1979-12":"1999-12"]
    assert len(h)==241
    lr=np.diff(np.log(h.to_numpy()));mo=d[1:].to_period("M");unique=mo.unique();assert len(unique)==240
    steps=np.zeros(n)
    for i,m0 in enumerate(unique):mask=mo==m0;steps[mask]=lr[i]/mask.sum()
    paths["transplant_1980_1999"]=gp[start]*np.r_[1.,np.exp(np.cumsum(steps))]
    periods={"full":("2006","2025"),"early":("2006","2011"),"mid":("2012","2018"),"late":("2019","2023"),"recent":("2024","2025"),"pre2024":("2006","2023"),"2022":("2022","2022")}
    def span(lo,hi):return max(0,d.searchsorted(pd.Timestamp(lo+"-01-01"))-1),d.searchsorted(pd.Timestamp(hi+"-12-31"),side="right")
    result=dict(status="EXPLORATORY_DIVERSIFICATION_CONTROLS",hashes=hashes,cash_source=cm,fixture_sha=meta["summary"]["fixture_sha256"],
      metrics=[],pairs=[],fundamental_inventory={},limits=["All models seen-sample; no PIT fundamental inputs, no actual RSI70 or production changes. Equity sleeves share aggregate R35 exposure, target-weight blending not independent NAV. Cash75 deliberately reduces risk, not same exposure.",
      "Actual gold path plus three synthetic inverse-cycle stress paths; transplanted monthly returns smoothed within month; no claim of historical synchronous simulation.",
      "Gold cap trade-time only; annual stock rebalances plus target changes; missing quote recovery hypothetical. Index25 adds SPY, not a fundamental sleeve."])
    # Inspect the actual pinned mirror rather than assuming dataset availability.
    manifest=Path(a.out)/"mirror-manifest.json"
    if manifest.exists():
        mm=json.loads(manifest.read_text())
        result["fundamental_inventory"]["manifest_files"]=[{k:x[k] for k in ("name","size","sha256") if k in x} for x in mm["files"]]
    with duckdb.connect(":memory:") as c:
        for key,path in (("prices",Path(a.root)/"data/prices.parquet"),("membership",Path(a.root)/"data/universe/membership_intervals.parquet")):
            c.read_parquet(str(path)).create_view(key)
            result["fundamental_inventory"][key]=c.execute("DESCRIBE "+key).df()[["column_name","column_type"]].to_dict("records")
    curves={}
    for path,p in paths.items():
        # All gold arms included in all stock models in actual history; adverse
        # paths test baseline, prior ensemble, index, broad momentum controls.
        ekeys=list(eq) if path=="actual" else ["R35","ensemble","index25","broad30_25"]
        for k in ekeys:
            for g,(scale,floor,frac,cap) in gold.items():
                w=eq[k]*scale;active=w.any(axis=0);w=w[:,active]
                scenarios=(("primary",10,1.),("cost30",30,1.),("recovery0",10,0.)) if path=="actual" else (("primary",10,1.),("cost30",30,1.))
                for tag,bp,rec in scenarios:
                    nav,st,_,_=allocate(px[start:,active],p,w,frac,force,monthly,bp,rec,cr[start:],floor,cap)
                    curves[path,k,g,tag]=nav;mp={}
                    for lab,(lo,hi) in periods.items():
                        if path!="actual" and lab!="full":continue
                        l,r=span(lo,hi);mp[lab]=metric(nav[l:r],spy[start+l:start+r],d[l:r])
                    exposure=w.sum(axis=1)
                    # Number of positive target names and Herfindahl effective count,
                    # not realized holdings; cash excluded from normalized count.
                    norm=np.divide(w,exposure[:,None],out=np.zeros_like(w),where=exposure[:,None]>0)
                    hh=np.sum(norm*norm,axis=1);live=hh>0
                    result["metrics"].append(dict(path=path,equity=k,gold=g,scenario=tag,periods=mp,mean_stock_target=float(exposure.mean()),
                        mean_names=float((w[live]>0).sum(axis=1).mean()),effective_names=float(np.mean(1/hh[live])),**st))
                print("SLX05A_MODEL",path,k,g,flush=True)
    # Paired comparisons at fixed gold architecture, including comparisons of
    # complex stock sleeve to ordinary index and wider raw momentum sleeve.
    for k in eq:
        if k=="R35":continue
        for g in gold:
            bases=["R35"] if k!="ensemble" else ["R35","cash75","index25","raw25","raw6m25","broad30_25"]
            for b in bases:
                ratio=pd.Series(np.log(curves["actual",k,g,"primary"]/curves["actual",b,g,"primary"]),index=d)
                by=ratio.diff().dropna().groupby(d[1:].year).sum()
                result["pairs"].append(dict(equity=k,base=b,gold=g,annual_log=float(by.mean()),positive_years=int((by>0).sum()),bootstrap=bootstrap(ratio.resample("ME").last().diff().dropna())))
    pd.DataFrame({"__".join(k):v for k,v in curves.items()},index=d).to_csv(out/"slx05a_nav.csv.gz",compression="gzip")
    (out/"slx05a.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX05A_RESULT "+json.dumps(result,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
