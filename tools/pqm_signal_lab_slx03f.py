"""SLX03F: adverse gold return stress; not a historical backtest.
No refitting. Keep original 2006-25 equity/cash path and daily GLD
fluctuations, apply deterministic log-return drift to make standalone gold
CAGR 0% or -4.27% (historical 1980-2000 monthly average CAGR).
Also replay the 1980-99 monthly average return path, mapped to 2006-25
sessions with uniform within-month log accrual. No timing signals on the
smoothed historical transplant. Cross-period pairing is artificial.
"""
import argparse,json
from pathlib import Path
import duckdb,numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_sl04b3b4 import metric
from pqm_signal_lab_slx03c2 import cash_series
from pqm_signal_lab_slx03e import allocate,votes,tests
def main():
    a=argparse.ArgumentParser()
    for k in ("root","bridge","targets","out"):a.add_argument("--"+k)
    a.add_argument("--selftest",action="store_true");a=a.parse_args();tests()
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
    ix={k:i for i,k in enumerate(names)};cols=sorted(set(ix[k] for k in t.ticker));ii={names[j]:i for i,j in enumerate(cols)}
    champ=np.zeros((len(ds),len(cols)))
    for r in t.itertuples(index=False):champ[ds.get_loc(pd.Timestamp(r.date))+1,ii[r.ticker]]=r.w
    np.testing.assert_allclose(champ[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],atol=1e-12,rtol=0)
    cw=champ[ds.get_loc(d[0]):].copy();cw[0]=0

    vs,monthly=votes(gp,dates,start,cr);annual=monthly & np.r_[False,d.month[:-1]==12]
    zero=np.zeros(len(d));one=np.r_[0.,np.ones(len(d)-1)]
    n=len(d)-1;real=float((gp[-1]/gp[start])**(252/n)-1)
    paths={"actual":gp.copy()}
    for label,goal in (("flat",0.),("bear_drift",-.042691890473025795)):
        # Apply same constant log adjustment to warmup and evaluation; avoids
        # artificially discontinuous lookback at first signal.
        shift=(np.log1p(goal)-np.log1p(real))/252
        p=gp*np.exp(shift*(np.arange(len(gp))-start))
        assert abs((p[-1]/p[start])**(252/n)-1-goal)<1e-10
        paths[label]=p
    path=Path(__file__).resolve().parents[1]/"evidence/inputs/pink_sheet_gold_monthly_1971_2025.csv"
    hist=pd.read_csv(path);h=hist.set_index("Date").Price.loc["1979-12":"1999-12"]
    assert len(h)==241
    lr=np.diff(np.log(h.to_numpy()));periods=d[1:].to_period("M");unique=periods.unique();assert len(unique)==240
    steps=np.zeros(n)
    for i,mo in enumerate(unique):
        mask=periods==mo;steps[mask]=lr[i]/mask.sum()
    p=gp.copy();p[start+1:]=gp[start]*np.exp(np.cumsum(steps));paths["transplant_1980_1999"]=p
    result=dict(status="SYNTHETIC_STRESS_ONLY",cash_source=cm,hashes=hashes,scenarios=[],rows=[],limits=["Synthetic stress: stocks and cash held to original 2006-25 path; no causal or historical cross-asset claim.","Drift changes only long-run gold growth, daily log return deviations preserved. Monthly transplant smooths returns and ignores true intramonth risk.","Trade-time caps and core targets not continuous; no live changes."])
    for label,p in paths.items():
        rr=p[start:]/p[start];result["scenarios"].append(dict(name=label,gold_cagr=float(rr[-1]**(252/n)-1),gold_mdd=float(np.min(rr/np.maximum.accumulate(rr)-1))))
        vv,_=votes(p,dates,start,cr)
        configs={"cash":(1,0,zero,1),"cash95":(.95,0,zero,1),"cash90":(.90,0,zero,1),
          "core5":(.95,.05,zero,.05),"core10":(.90,.10,zero,.10),"reserve50":(1,0,.5*one,1),
          "reserve_cap10":(1,0,.5*one,.10),"reserve_cap20":(1,0,.5*one,.20),
          "core5_reserve":(.95,.05,.25*one,.20),"core10_reserve":(.90,.10,.25*one,.20)}
        if label!="transplant_1980_1999":
            configs.update(signal_ma=(1,0,.5*vv["ma"],.20),signal_vote_fraction=(1,0,.5*vv["vote_fraction"],.20),signal_vol_budget=(1,0,.5*vv["vol_budget"],.20))
        for k,(scale,floor,frac,cap) in configs.items():
            for bp in (10,30):
                nav,st,_,_=allocate(px[start:,cols],p[start:],cw*scale,frac,annual,monthly,bp,1.,cr[start:],floor,cap)
                result["rows"].append(dict(path=label,model=k,bp=bp,metrics=metric(nav,spy[start:],d),**st))
        print("SLX03F_PATH",label,flush=True)
    (out/"slx03f.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX03F_RESULT "+json.dumps(result,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
