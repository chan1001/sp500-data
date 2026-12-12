"""SLX26B: market breadth overlay, frozen rules and matched SPY/R35 controls.
Monthly membership at signal time; no subsequent member list, no new data.
"""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd,duckdb
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_sl04b3b4 import metric,bootstrap
from pqm_signal_lab_slx03c2 import cash_series
from pqm_signal_lab_slx07 import daily_flags
from pqm_signal_lab_slx16 import allocate_verified,tests
from phase import verified_events
def build(dates,px,spy,m,start):
    d=dates[start:];monthly=np.r_[False,d.to_period("M")[1:]!=d.to_period("M")[:-1]];last=np.r_[monthly[1:],True]
    out={k:np.ones(len(d)) for k in ("base","spy200","breadth200","breadth12","breadth_vote","breadth_divergence")}
    rows=[];state={k:1. for k in out}
    for i in range(len(d)-1):
        if i==0 or last[i]:
            j=start+i;t=d[i];ids=m[m.date==t].col_id.to_numpy(int);p=px[j-252:j+1,ids];ok=np.isfinite(p).all(axis=0)&(p>0).all(axis=0);p=p[:,ok]
            assert len(ids)>0 and ok.mean()>=.8,(t,len(ids),ok.mean())
            b200=float((p[-1]>p[-200:].mean(axis=0)).mean());b12=float((p[-1]>p[0]).mean());s=bool(spy[j]>spy[j-199:j+1].mean())
            state=dict(base=1.,spy200=1. if s else .5,breadth200=1. if b200>=.5 else .5,breadth12=1. if b12>=.5 else .5,breadth_vote=1. if sum([s,b200>=.5,b12>=.5])>=2 else .5,breadth_divergence=.5 if s and b200<.5 and b12<.5 else 1.)
            rows.append(dict(date=str(t.date()),n=len(ids),eligible=int(ok.sum()),b200=b200,b12=b12,spy200=s,**{k:v for k,v in state.items() if k not in ("spy200",)}))
        for k in out:out[k][i+1]=state[k]
    return out,monthly,rows
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",required=True);p.add_argument("--out",required=True);a=p.parse_args();tests();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    dates,names,px,spy,m,h=load(a.root);start=dates.get_loc(pd.Timestamp("2009-12-31"));d=dates[start:];cash,_=cash_series(dates,out)
    f,_=load_bridge("evidence/sl02b_frozen_state_bridge.json");t,_=decode_targets("evidence/sl03b2_frozen_target_bridge.json","evidence/sl02b_frozen_state_bridge.json")
    ds=dates[dates>=pd.Timestamp("1999-12-31")];assert np.array_equal(ds.to_numpy(dtype="datetime64[ns]"),f.index.to_numpy(dtype="datetime64[ns]"))
    ix={k:i for i,k in enumerate(names)};cols=sorted(set(t.ticker));u={k:i for i,k in enumerate(cols)}
    w=np.zeros((len(ds),len(cols)))
    for r in t.itertuples(index=False):w[ds.get_loc(pd.Timestamp(r.date))+1,u[r.ticker]]=r.w
    np.testing.assert_allclose(w[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],atol=1e-12,rtol=0)
    w=w[ds.get_loc(d[0]):].copy();w[0]=0
    with duckdb.connect(":memory:") as c:
        c.read_parquet(str(Path(a.root)/"data/prices.parquet")).create_view("p")
        q=c.execute("SELECT date,adj_close FROM p WHERE ticker='GLD' AND isfinite(adj_close) AND adj_close>0 AND coalesce(source,'')<>'carried-patch' ORDER BY date").df()
    q.date=pd.to_datetime(q.date);gp=q.set_index("date").adj_close.reindex(dates).to_numpy();flags,mo=daily_flags(gp,dates,start)
    s,monthly,rows=build(dates,px,spy,m,start);np.testing.assert_array_equal(mo,monthly);annual=monthly&np.r_[False,d.month[:-1]==12]
    events=verified_events(dates,start,names);vv={}
    for i,k,v in events:
        if i>0 and k in u:vv.setdefault(i,[]).append((u[k],v))
    old=pd.read_csv("lab24/results/path_6/nav.csv.gz",index_col=0,parse_dates=True);assert np.array_equal(old.index.to_numpy(dtype="datetime64[ns]"),d.to_numpy(dtype="datetime64[ns]"))
    curves={};metrics=[];pairs=[];parity={}
    periods={"full":("2010","2025"),"early":("2010","2016"),"late":("2017","2025"),"pre2024":("2010","2023"),"2022":("2022","2022")}
    for base in ("SPY","R35_cash","R35_gold"):
        q=px[start:,[ix[k] for k in cols]] if base!="SPY" else spy[start:,None];ww=w if base!="SPY" else np.r_[0.,np.ones(len(d)-1)][:,None]
        for k,z in s.items():
            for sc,bp,rec in (("primary",10,1.),("cost30",30,1.),("unresolved_zero",10,0.)):
                # Breadth scales only equity target; stock exposure changes at next close.
                # SPY control annual rebalance, R35 original annual and target-change events.
                nav,st,_,_=allocate_verified(q,gp[start:],ww*z[:,None],.5*flags["vote2"] if base=="R35_gold" else np.zeros(len(d)),annual,monthly,bp,rec,cash[start:],verified=vv if base!="SPY" else {})
                if k=="base" and base in ("SPY","R35_gold"):
                    ref=old[("R35" if base=="R35_gold" else "SPY")+"__"+sc].to_numpy();np.testing.assert_allclose(nav,ref,rtol=1e-12,atol=1e-7);parity[base+"_"+sc]=float(abs(nav-ref).max())
                mp={}
                for lab,(lo,hi) in periods.items():
                    l=max(0,d.searchsorted(pd.Timestamp(lo+"-01-01"))-1);r=d.searchsorted(pd.Timestamp(hi+"-12-31"),side="right");mp[lab]=metric(nav[l:r],spy[start+l:start+r],d[l:r])
                curves[base,k,sc]=nav;metrics.append(dict(base=base,model=k,scenario=sc,periods=mp,half_target_days=int((z==.5).sum()),**st))
    for (b,k,sc),nav in curves.items():
        if k=="base":continue
        ratio=pd.Series(np.log(nav/curves[b,"base",sc]),index=d);yr=ratio.diff().dropna().groupby(d[1:].year).sum()
        ci=next(q for q in bootstrap(ratio.resample("ME").last().diff().dropna()) if q["block"]==12) if sc=="primary" else None
        pairs.append(dict(base=b,model=k,scenario=sc,mean=float(yr.mean()),wins=int((yr>1e-12).sum()),ci=[ci["lo"],ci["hi"]] if ci else None))
    result=dict(metrics=metrics,pairs=pairs,coverage=rows,parity=parity,limits=["2010-25 already seen; breadth from historical month-end membership and complete trailing 253 closes, not full market breadth. Fixed 50% threshold and 50% equity reduction, monthly T+1 execution. Breadth vote includes SPY trend. Divergence reduces only when SPY above MA200 but both breadth measures weak. R35 gold vote can allocate part of newly freed reserve, hence cash-only control. No RSI70, six verified cash exits only."])
    (out/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False));pd.DataFrame({"__".join(k):v for k,v in curves.items()},index=d).to_csv(out/"nav.csv.gz",compression="gzip")
    print("SLX26B_RESULT "+json.dumps(dict(metrics=[dict(base=r["base"],model=r["model"],scenario=r["scenario"],full=r["periods"]["full"],pre=r["periods"]["pre2024"]["cagr"],y22=r["periods"]["2022"]["cagr"],half=r["half_target_days"]) for r in metrics],pairs=pairs,parity=parity,coverage_min=min(r["eligible"]/r["n"] for r in rows)),separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
