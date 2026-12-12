"""SLX03B: post-A exploratory reserve decomposition and eight ETF coverage repair.
Fixed candidates before B run. BIL absent in A; extended pool excludes it and
uses SHY (not cash). Same calendar, mirror, replay and costs. Reserve legs
tested separately and partial risk reserve; trend-filter each leg to SHY.
Same requested stock targets. Changed reserve weights may rebalance stocks.
No independent OOS, no live modifications."""

import argparse,json
from pathlib import Path
import duckdb,numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load,EXPECTED
from pqm_signal_lab_sl02 import digest
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_sl04b3b4 import replay,metric,bootstrap,selftest
CORE=("SPY","IEF","GLD","SHY")
EXT=CORE+("QQQ","EFA","EEM","TLT")
SCENARIOS=(("primary",10,1.),("cost30",30,1.),("recovery0",10,0.))
def weights(p,past,names):
    ix={k:i for i,k in enumerate(names)};n=len(names)
    def vec(d):
        w=np.zeros(n)
        for k,v in d.items():w[ix[k]]=v
        return w
    risk=[k for k in names if k not in ("SHY","BIL")]
    reserve="BIL" if "BIL" in names else "SHY"
    r6=p/past[-127]-1;r12=p/past[0]-1
    ma=past[-200:].mean(axis=0)
    s=(r6+r12)/2
    # Rank only risk assets, then positive absolute trend; no replacement.
    rank=sorted(risk,key=lambda k:(-s[ix[k]],k))[:2]
    dual={}
    for k in rank:
        t=k if r12[ix[k]]>0 else reserve
        dual[t]=dual.get(t,0)+.5
    trend={}
    for k in risk:
        t=k if p[ix[k]]>ma[ix[k]] else reserve
        trend[t]=trend.get(t,0)+1/len(risk)
    return dict(spy=vec({"SPY":1}),balanced=vec({"SPY":.6,"IEF":.4}),
        permanent=vec({"SPY":.25,"IEF":.25,"GLD":.25,reserve:.25}),
        risk_equal=vec({k:1/len(risk) for k in risk}),
        dual=vec(dual),trend=vec(trend),reserve=vec({reserve:1}))
def make_targets(p,names,days,start):
    out={};state=None
    d=days[start:];mo=d.to_period("M");last=np.r_[mo[1:]!=mo[:-1],True];force=np.r_[False,last[:-1]]
    for i,t in enumerate(d[:-1]):
        if i==0 or last[i]:
            j=start+i;assert j>=252
            state=weights(p[j],p[j-252:j+1],names)
            if not out:out={k:[np.zeros(len(names))] for k in state}
        for k,v in state.items():out[k].append(v.copy())
    out={k:np.array(v) for k,v in out.items()}
    for v in out.values():
        assert np.all(v>=0) and np.allclose(v[1:].sum(axis=1),1)
    return out,force
def tests():
    selftest()
    p=np.ones((300,4));p[-1]=[2,.9,1.4,1.01]
    w=weights(p[-1],p[-253:],CORE)
    np.testing.assert_allclose(w["dual"],[.5,0,.5,0])
    p[-1]=[.8,.9,.7,1.01]
    w=weights(p[-1],p[-253:],CORE)
    np.testing.assert_allclose(w["dual"],[0,0,0,1])
    np.testing.assert_allclose(w["trend"],[0,0,0,1])
    print("PASS allocation and cash fallback")
def main():
    a=argparse.ArgumentParser()
    for k in ("root","bridge","targets","out"):a.add_argument("--"+k)
    a.add_argument("--selftest",action="store_true");a=a.parse_args()
    tests()
    if a.selftest:return
    dates,names,px,spy,m,hashes=load(a.root);f,meta=load_bridge(a.bridge);t,tm=decode_targets(a.targets,a.bridge)
    ds=dates[dates>=pd.Timestamp("1999-12-31")]
    assert len(ds)==6540 and np.array_equal(ds.to_numpy(dtype="datetime64[ns]"),f.index.to_numpy(dtype="datetime64[ns]"))
    root=Path(a.root);path=root/"data/prices.parquet";assert digest(path)==EXPECTED["prices"]
    with duckdb.connect(":memory:") as c:
        c.read_parquet(str(path)).create_view("p")
        c.register("etfs",pd.DataFrame({"ticker":list(EXT)}))
        c.read_csv(str(root/"data/no_trade_days.csv"),header=True,all_varchar=True).create_view("nt")
        q=c.execute("""SELECT p.date,p.ticker,p.adj_close,p.source FROM p JOIN etfs e USING(ticker)
          LEFT JOIN nt ON nt.ticker=p.ticker AND CAST(nt.date AS DATE)=p.date
          WHERE p.date<=DATE '2025-12-31' AND isfinite(p.adj_close) AND p.adj_close>0
          AND coalesce(p.source,'')<>'carried-patch' AND nt.ticker IS NULL ORDER BY p.date,p.ticker""").df()
    assert not q.duplicated(["date","ticker"]).any()
    q.date=pd.to_datetime(q.date);z=q.pivot(index="date",columns="ticker",values="adj_close").reindex(index=dates,columns=EXT)
    coverage={k:dict(first=str(z[k].first_valid_index()),last=str(z[k].last_valid_index()),n=int(z[k].count()),sources=q.loc[q.ticker==k,"source"].value_counts().to_dict()) for k in EXT}
    print("ETF_COVERAGE",json.dumps(coverage,default=int),flush=True)
    ix={k:i for i,k in enumerate(names)};cols=sorted(set(ix[k] for k in t.ticker))
    ii={names[j]:i for i,j in enumerate(cols)}
    champ=np.zeros((len(ds),len(cols)))
    for r in t.itertuples(index=False):champ[ds.get_loc(pd.Timestamp(r.date))+1,ii[r.ticker]]=r.w
    np.testing.assert_allclose(champ[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],atol=1e-12,rtol=0)
    result=dict(status="SEEN_SAMPLE_RESERVE_DECOMPOSITION",coverage=coverage,hashes=hashes,fixture_sha=meta["summary"]["fixture_sha256"],pools=[],metrics=[],pairs=[],correlations=[],limits=["ETF universe chosen retrospectively, survivorship of funds; no pre-inception series.",
      "Cash zero; SHY/BIL is a traded fund, not risk-free cash. Total return adjusted close; no independent ETF price-source recheck.",
      "Champion is frozen target replay proxy excluding RSI70; historical missing quotes hypothetical recovery.",
      "Hybrid uses direct target weights, rebalance whole book on any changed target and monthly, matched controls; not independent sleeve accounting.",
      "All results seen-sample; no parameter search, no live changes."])
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    for pool,assets,begin in (("core",CORE,"2005-12-30"),("extended",EXT,"2008-12-31")):
        if pd.Timestamp(begin) not in dates:raise ValueError(begin)
        start=dates.get_loc(pd.Timestamp(begin));d=dates[start:]
        p=z[list(assets)].to_numpy();bad=~np.isfinite(p[start-252:])
        details={k:int(v) for k,v in zip(assets,bad.sum(axis=0))}
        if bad.any():
            result["pools"].append(dict(pool=pool,status="BLOCKED_MISSING",missing=details));continue
        result["pools"].append(dict(pool=pool,status="OK",missing=details,start=str(d[1].date()),end=str(d[-1].date())))
        et,monthly=make_targets(p,assets,dates,start)
        # Prefix perturbation: future observations cannot alter earlier weights.
        cut= min(start+504,len(dates)-2);alter=p.copy();alter[cut+1:]*=1.5
        alt,_=make_targets(alter,assets,dates,start)
        for k in et:np.testing.assert_array_equal(et[k][:cut-start+2],alt[k][:cut-start+2])
        cw=champ[ds.get_loc(pd.Timestamp(begin)):].copy();cw[0]=0
        assert len(cw)==len(d)
        annual=monthly & np.r_[False,d.month[:-1]==12]
        ew=np.zeros((len(d),len(assets)))
        panel=np.column_stack((px[start:,cols],p[start:]))
        def join(a,b):return np.column_stack((a,b))
        models={k:(p[start:],w,monthly if k!="spy" else np.zeros(len(d),bool)) for k,w in et.items() if pool=="extended" or k=="spy"}
        models.update(champion=(panel,join(cw,ew),annual),
                      champion_monthly=(panel,join(cw,ew),monthly),
                      champion75_cash=(panel,join(cw*.75,ew),monthly))
        for k in ("balanced","permanent","dual","trend"):
            models["hybrid_"+k]=(panel,join(.75*cw,.25*et[k]),monthly)
        left=1-cw.sum(axis=1);left[0]=0
        models["reserve_short"]=(panel,join(cw,et["reserve"]*left[:,None]),annual)
        # Reserve choice independent of champion state; same fraction of reserve invested.
        defensive=ew.copy();defensive[1:,assets.index("IEF")]=.5;defensive[1:,assets.index("GLD")]=.5
        models["reserve_bond_gold"]=(panel,join(cw,defensive*left[:,None]),annual)
        # Same requested equity exposure for every reserve comparison.
        short=et["reserve"]
        for asset in ("IEF","GLD"):
            leg=ew.copy();leg[1:,assets.index(asset)]=1
            models["reserve_"+asset.lower()]=(panel,join(cw,leg*left[:,None]),annual)
        models["reserve_half_bond_gold_half_short"]=(panel,join(cw,(.5*defensive+.5*short)*left[:,None]),annual)
        trenddef=ew.copy();current=None
        for i in range(len(d)-1):
            if i==0 or monthly[i+1]:
                j=start+i;current=np.zeros(len(assets))
                for asset in ("IEF","GLD"):
                    q=assets.index(asset)
                    k=q if p[j,q]>p[j-199:j+1,q].mean() else assets.index("SHY")
                    current[k]+=.5
            trenddef[i+1]=current
        models["reserve_trend_bond_gold"]=(panel,join(cw,trenddef*left[:,None]),annual)
        if pool=="core":
            models={k:v for k,v in models.items() if k=="champion" or k.startswith("reserve_")}
        curves={}
        for k,(prices,w,force) in models.items():
            assert np.all(w>=-1e-10) and np.max(w.sum(axis=1))<=1+1e-10
            active=w.any(axis=0)
            for tag,bp,rec in SCENARIOS:
                nav,stats=replay(prices[:,active],w[:,active],force&(w.sum(axis=1)>0),bp,rec)
                curves[k,tag]=nav
                periods={}
                for lab,lo,hi in (("full",d[1],d[-1]),("gfc","2007-10-01","2009-03-31"),("2010s","2010-01-01","2019-12-31"),("recent","2020-01-01","2025-12-31"),("2022","2022-01-01","2022-12-31")):
                    l=max(0,d.searchsorted(pd.Timestamp(lo))-1);r=d.searchsorted(pd.Timestamp(hi),side="right")
                    if r-l>1:periods[lab]=metric(nav[l:r],spy[start+l:start+r],d[l:r])
                result["metrics"].append(dict(pool=pool,model=k,scenario=tag,periods=periods,**stats))
            print("SLX03B_MODEL",pool,k,flush=True)
        base=curves["champion","primary"]
        for k in models:
            controls=("champion","champion75_cash") if k.startswith("hybrid_") else (("champion","reserve_short") if k.startswith("reserve_") and k!="reserve_short" else ("champion",))
            for control in controls:
                if k==control:continue
                for tag,_,_ in SCENARIOS:
                    ratio=pd.Series(np.log(curves[k,tag]/curves[control,tag]),index=d)
                    dd=ratio.diff().dropna();by=dd.groupby(dd.index.year).sum()
                    result["pairs"].append(dict(pool=pool,model=k,control=control,scenario=tag,annual_log=float(dd.mean()*252),positive_years=int((by>0).sum()),years=len(by),bootstrap=bootstrap(ratio.resample("ME").last().diff().dropna()) if tag=="primary" else []))
            r=pd.Series(curves[k,"primary"],index=d).resample("ME").last().pct_change().dropna()
            b=pd.Series(base,index=d).resample("ME").last().pct_change().dropna()
            result["correlations"].append(dict(pool=pool,model=k,monthly_corr=float(r.corr(b)),negative_champion_months=int((b<0).sum()),mean_on_negative_champion=float(r[b<0].mean())))
        pd.DataFrame({"__".join(k):v for k,v in curves.items()},index=d).to_csv(out/f"slx03b_{pool}_nav.csv.gz",compression="gzip")
    result["status"]="SEEN_SAMPLE_RESERVE_DECOMPOSITION" if any(x["status"]=="OK" for x in result["pools"]) else "BLOCKED_DATA"
    (out/"slx03b.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX03B_RESULT "+json.dumps(result,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
