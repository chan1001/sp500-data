"""SLX20 frozen equity sleeves + gold reserve architecture. No new financial downloads."""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd,duckdb
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_sl04b3b4 import metric,bootstrap
from pqm_signal_lab_slx03c2 import cash_series
from pqm_signal_lab_slx07 import daily_flags,selftest
from pqm_signal_lab_slx16 import allocate_verified,tests
from pqm_signal_lab_slx17b import combine

def mix3(curves,weights,annual,bp):
    units=np.array(weights)*10000.;v=[units.sum()];fee=0.
    for i in range(1,len(annual)):
        units*=np.array([x[i]/x[i-1] for x in curves])
        if annual[i]:
            total=units.sum();target=np.array(weights)*total
            # same convention as SLX17B: total absolute sleeve transfers * cost
            drag=bp/10000*np.abs(units-target).sum();fee+=drag
            units=np.array(weights)*(total-drag)
        v.append(units.sum())
    return np.array(v),fee

def main():
    p=argparse.ArgumentParser()
    for k in ("root","out"):p.add_argument("--"+k,required=True)
    a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True);tests();selftest()
    dates,names,px,spy,m,hashes=load(a.root);f,meta=load_bridge("evidence/sl02b_frozen_state_bridge.json");t,tm=decode_targets("evidence/sl03b2_frozen_target_bridge.json","evidence/sl02b_frozen_state_bridge.json")
    ds=dates[dates>=pd.Timestamp("1999-12-31")];assert np.array_equal(ds.to_numpy(dtype="datetime64[ns]"),f.index.to_numpy(dtype="datetime64[ns]"))
    ix={k:i for i,k in enumerate(names)};start=dates.get_loc(pd.Timestamp("2009-12-31"));d=dates[start:];n=len(d)-1
    cash,cm=cash_series(dates,out);assert np.isfinite(cash[start-252:]).all()
    with duckdb.connect(":memory:") as c:
        c.read_parquet(str(Path(a.root)/"data/prices.parquet")).create_view("p")
        q=c.execute("SELECT date,adj_close FROM p WHERE ticker='GLD' AND isfinite(adj_close) AND adj_close>0 AND coalesce(source,'')<>'carried-patch' ORDER BY date").df()
    q.date=pd.to_datetime(q.date);assert q.date.is_unique
    gp=q.set_index("date").adj_close.reindex(dates).to_numpy();assert np.isfinite(gp[start-252:]).all()
    cols=sorted({ix[k] for k in t.ticker});u={j:i for i,j in enumerate(cols)}
    cw=np.zeros((len(ds),len(cols)))
    for r in t.itertuples(index=False):cw[ds.get_loc(pd.Timestamp(r.date))+1,u[ix[r.ticker]]]=r.w
    np.testing.assert_allclose(cw[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],atol=1e-12,rtol=0)
    cw=cw[ds.get_loc(d[0]):].copy();cw[0]=0
    audit=json.loads(Path("evidence/slx15d_exit_audit_20261212.json").read_text())["result"]["rows"]
    terms=json.loads(Path("evidence/slx15d_primary_cash_terms_20261212.json").read_text())["cases"];verified={}
    for x in terms:
        e=next(r for r in audit if r["ticker"]==x["ticker"] and r["last"]==x["last"]);j=ix[e["ticker"]]
        if j in u:verified.setdefault(dates.get_loc(pd.Timestamp(e["gap"]))-start,[]).append((u[j],x["cash"]/x["raw_close"]))
    old=pd.read_csv("lab19/results/nav.csv.gz",index_col=0,parse_dates=True)
    assert old.index.is_unique and np.array_equal(old.index.to_numpy(dtype="datetime64[ns]"),d.to_numpy(dtype="datetime64[ns]")), (str(old.index),str(d))
    old.index=d
    paths={"actual":gp[start:].copy()};real=(paths["actual"][-1]/paths["actual"][0])**(252/n)-1
    for key,target in (("flat",0.),("bear_drift",-.042691890473025795)):
        paths[key]=paths["actual"]*np.exp((np.log1p(target)-np.log1p(real))/252*np.arange(len(d)))
    h=pd.read_csv("evidence/inputs/pink_sheet_gold_monthly_1971_2025.csv").set_index("Date").Price.loc["1979-12":"1995-12"]
    assert len(h)==193
    lr=np.diff(np.log(h.to_numpy()));mo=d[1:].to_period("M");unique=mo.unique();assert len(unique)==192
    steps=np.zeros(n)
    for i,m0 in enumerate(unique):
        mask=mo==m0;steps[mask]=lr[i]/mask.sum()
    paths["transplant_1980_1995"]=gp[start]*np.r_[1.,np.exp(np.cumsum(steps))]
    periods={"full":("2010","2025"),"early":("2010","2016"),"late":("2017","2025"),"pre2024":("2010","2023"),"2022":("2022","2022")}
    def mp(nav):
        res={}
        for lab,(lo,hi) in periods.items():
            l=max(0,d.searchsorted(pd.Timestamp(lo+"-01-01"))-1);r=d.searchsorted(pd.Timestamp(hi+"-12-31"),side="right")
            res[lab]=metric(nav[l:r],spy[start+l:start+r],d[l:r])
        return res
    records=[];curves={};pairs=[];parity={}
    # Frozen independent sleeves. All rely on retrospective issuer candidates except price-only.
    sleeves={"SPY":"SPY","price":"raw_all","cash_assets":"cash_assets_prior365","cash_blend":"cash_assets_blend_prior365","cash_margin":"margin_prior365"}
    for path,g in paths.items():
        whole=gp.copy();whole[start:]=g;flags,monthly=daily_flags(whole,dates,start)
        annual=monthly&np.r_[False,d.month[:-1]==12]
        one=np.r_[0.,np.ones(n)];zero=np.zeros(len(d));vote=flags["vote2"]
        models={"cash":(1.,0.,zero,1.),"dynamic_always":(1.,0.,.5*one,1.),"dynamic_vote":(1.,0.,.5*vote,1.),"core10":(.9,.1,zero,1.),"core10_cap20":(.9,.1,.25*vote,.2),"core10_uncapped":(.9,.1,.25*vote,1.),"core10_uncapped_half":(.9,.1,.5*vote,1.)}
        scenarios=[("primary",10,1.),("cost30",30,1.)]+([("unresolved_zero",10,0.)] if path=="actual" else [])
        def rec(model,sc,nav,**st):
            curves[path,model,sc]=nav;records.append(dict(path=path,model=model,scenario=sc,periods=mp(nav),**st))
        for sc,bp,recovery in scenarios:
            # Gold-only sleeve, purchase on first session close, hold thereafter.
            wg=np.ones((len(d),1));wg[0]=0
            gn,_,_,_=allocate_verified(g[:,None],g,wg,zero,np.zeros(len(d),bool),monthly,bp,1.,cash[start:])
            for key,(scale,floor,frac,cap) in models.items():
                if path!="actual" and key=="cash":
                    # Same cash-only path independent of gold; reuse actual ledger.
                    r=curves["actual","R35_cash",sc];st={}
                else:
                    r,st,_,_=allocate_verified(px[start:,cols],g,cw*scale,frac,annual,monthly,bp,recovery,cash[start:],floor,cap,verified=verified)
                rec("R35_"+key,sc,r,**st)
                if path=="actual" and key=="dynamic_vote":
                    err=float(np.max(np.abs(r-old["R35__"+sc].to_numpy())))
                    assert np.allclose(r,old["R35__"+sc],rtol=1e-12,atol=1e-7),err;parity[sc]=err
                for name,s in sleeves.items():
                    y=old[s+"__"+sc].to_numpy();nav,fee=combine(r,y,annual,bp)
                    rec(name+"_"+key,sc,nav,transfer_fee=fee)
                    if path=="actual" and key=="dynamic_vote":
                        assert np.allclose(nav,old["mix_"+s+"__"+sc],rtol=1e-12,atol=1e-7)
                    if key=="dynamic_vote":
                        # Total portfolio strategic gold target 10%, 75/25 split of remaining 90%.
                        nav,fee=mix3([r,y,gn],[.675,.225,.10],annual,bp)
                        rec(name+"_totalcore10",sc,nav,transfer_fee=fee)
                if key=="dynamic_vote":
                    nav,fee=combine(r,r,annual,bp);np.testing.assert_allclose(nav,r,rtol=1e-12)
                    nav,fee=mix3([r,gn],[.9,.1],annual,bp);rec("R35_totalcore10",sc,nav,transfer_fee=fee)
            print("SLX20_PATH",path,sc,flush=True)
    for model in ("R35","SPY","price","cash_assets","cash_blend","cash_margin"):
        for key in ("dynamic_always","dynamic_vote","core10","core10_cap20","core10_uncapped","core10_uncapped_half","totalcore10"):
            x=curves["actual",model+"_"+key,"primary"];y=curves["actual",model+"_cash","primary"]
            ratio=pd.Series(np.log(x/y),index=d);a0=ratio.diff().dropna().groupby(d[1:].year).sum()
            pairs.append(dict(model=model,gold=key,annual_log=float(a0.mean()),wins=int((a0>0).sum()),bootstrap=bootstrap(ratio.resample("ME").last().diff().dropna())))
    res=dict(n=len(records),parity=parity,hashes=hashes,cash_source=cm,paths={k:float((v[-1]/v[0])**(252/n)-1) for k,v in paths.items()},records=records,pairs=pairs,limits=["Frozen 2010-2025 R35 research target proxy and SLX19 independent sleeves; no exact RSI70. All history seen. Strategic core inside R35 sleeve is 10% target of R35 capital on stock/gold events, not hard daily floor; totalcore10 instead annual 10% whole portfolio gold plus tactical R35 allocation; weight drifts. Uncapped means no extra portfolio cap, still limited by reserve and 25% or 50% of residual. Capped target not daily hard cap. Synthetic gold drift and 1980-1995 monthly averaged transplant are not synchronous historical markets; actual preperiod warmup. Six known cash exits, others hypothetical. No new identity or revenue certification. Transfer fees approximate."])
    (out/"result.json").write_text(json.dumps(res,indent=2,allow_nan=False))
    pd.DataFrame({"__".join(k):v for k,v in curves.items()},index=d).to_csv(out/"nav.csv.gz",compression="gzip")
    print("SLX20_RESULT "+json.dumps(dict(n=res["n"],parity=parity,paths=res["paths"],records=[dict(path=r["path"],model=r["model"],scenario=r["scenario"],full=r["periods"]["full"],pre2024=r["periods"]["pre2024"]["cagr"],mean_gold=r.get("mean_gold"),max_gold=r.get("max_gold")) for r in records],limits=res["limits"]),separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
