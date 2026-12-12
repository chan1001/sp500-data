"""SLX09A: staggered selection cohorts, same frozen aggregate R35 exposure.
Research only. Fixed hypotheses before execution, all history seen.
Month-end formation / next close execution; annual cohort held 12 months.
No individual R35 stops or sector constraint on challenger, no PIT fundamentals.
"""
import argparse,json
from pathlib import Path
import duckdb,numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_sl04b3b4 import metric,bootstrap
from pqm_signal_lab_slx03c2 import cash_series
from pqm_signal_lab_slx03e import allocate
from pqm_signal_lab_slx04 import select
from pqm_signal_lab_slx07 import daily_flags

def make_cohorts(dates,names,px,m,start):
    d=dates[start:];c=len(names);month=d.to_period("M");last=np.r_[month[1:]!=month[:-1],True];monthly=np.r_[False,last[:-1]]
    picks={};coverage=[]
    for t,g in m.groupby("date"):
        t=pd.Timestamp(t)
        if t<d[0]-pd.DateOffset(months=12) or t>=d[-1]:continue
        j=dates.get_loc(t);cols=g.col_id.to_numpy(int);p=px[j-252:j+1,cols];ok=np.isfinite(p).all(axis=0)
        cols=cols[ok];p=p[:,ok];assert len(cols)>=100
        z=select(p,cols);picks[t.to_period("M")]=z
        coverage.append(dict(date=str(t.date()),eligible=len(cols),members=len(g)))
    keys=("annual_raw","annual_dual","quarterly_dual","monthly_dual","stagger4","stagger12")
    weights={k:np.zeros((len(d),c)) for k in keys};state={k:np.zeros(c) for k in keys}
    for i,t in enumerate(d[:-1]):
        if i==0 or last[i]:
            mo=t.to_period("M");yr=mo if mo.month==12 else pd.Period(f"{mo.year-1}-12",freq="M")
            quarter=mo-(mo.month%3)
            group={"annual_raw":[(yr,"raw")],"annual_dual":[(yr,"raw6m")],"quarterly_dual":[(quarter,"raw6m")],"monthly_dual":[(mo,"raw6m")],
                   "stagger4":[(quarter-j*3,"raw6m") for j in range(4)],"stagger12":[(mo-j,"raw6m") for j in range(12)]}
            for k,gs in group.items():
                state[k]=np.zeros(c)
                for date,tag in gs:state[k][picks[date][tag]]+=1/(6*len(gs))
        for k in keys:weights[k][i+1]=state[k]
    for k,w in weights.items():np.testing.assert_allclose(w[1:].sum(axis=1),1,atol=1e-12)
    return weights,monthly,coverage

def tests():
    d=pd.bdate_range("2003-01-01","2008-12-31")
    px=np.exp(np.arange(len(d))[:,None]*np.arange(1,121)[None,:]/100000)
    ends=d.to_series().groupby(d.to_period("M")).max().values
    m=pd.DataFrame({"date":np.repeat(ends,120),"col_id":np.tile(np.arange(120),len(ends))})
    start=d.get_loc(pd.Timestamp("2005-12-30"));a,_,_=make_cohorts(d,list(range(120)),px,m,start)
    q=px.copy();q[start+101:]*=np.linspace(.8,1.3,120);b,_,_=make_cohorts(d,list(range(120)),q,m,start)
    for k in a:np.testing.assert_array_equal(a[k][:102],b[k][:102])
    np.testing.assert_allclose(a["annual_dual"],a["stagger12"])
    print("PASS cohort accounting, constant-ranking parity, future perturbation",flush=True)

def main():
    ap=argparse.ArgumentParser()
    for k in ("root","bridge","targets","out"):ap.add_argument("--"+k)
    ap.add_argument("--selftest",action="store_true");a=ap.parse_args();tests()
    if a.selftest:return
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    dates,names,px,spy,m,hashes=load(a.root);f,meta=load_bridge(a.bridge);t,tm=decode_targets(a.targets,a.bridge)
    ds=dates[dates>=pd.Timestamp("1999-12-31")];assert len(ds)==6540 and np.array_equal(ds.to_numpy(dtype="datetime64[ns]"),f.index.to_numpy(dtype="datetime64[ns]"))
    start=dates.get_loc(pd.Timestamp("2005-12-30"));d=dates[start:]
    cr,cm=cash_series(dates,out);assert np.isfinite(cr[start-252:]).all()
    with duckdb.connect(":memory:") as c:
        c.read_parquet(str(Path(a.root)/"data/prices.parquet")).create_view("p")
        q=c.execute("SELECT date,adj_close FROM p WHERE ticker='GLD' AND isfinite(adj_close) AND adj_close>0 AND coalesce(source,'')<>'carried-patch' ORDER BY date").df()
    q.date=pd.to_datetime(q.date);assert q.date.is_unique
    gp=q.set_index("date").adj_close.reindex(dates).to_numpy();assert np.isfinite(gp[start-252:]).all()
    ix={k:i for i,k in enumerate(names)};champ=np.zeros((len(ds),len(names)))
    for r in t.itertuples(index=False):champ[ds.get_loc(pd.Timestamp(r.date))+1,ix[r.ticker]]=r.w
    np.testing.assert_allclose(champ[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],atol=1e-12,rtol=0)
    cw=champ[ds.get_loc(d[0]):].copy();cw[0]=0;del champ
    ws,monthly,coverage=make_cohorts(dates,names,px,m,start)
    flags,mo=daily_flags(gp,dates,start);np.testing.assert_array_equal(mo,monthly)
    exp=cw.sum(axis=1);eq={"R35":cw}
    for k,z in ws.items():eq[k]=z*exp[:,None]
    for k in ("annual_dual","quarterly_dual","monthly_dual","stagger4","stagger12"):eq["mix_"+k]=.75*cw+.25*eq[k]
    del ws
    annual=monthly&np.r_[False,d.month[:-1]==12]
    quarterly=monthly&np.r_[False,np.isin(d.month[:-1],[3,6,9,12])]
    periods={"full":("2006","2025"),"early":("2006","2011"),"mid":("2012","2018"),"late":("2019","2023"),"recent":("2024","2025"),"pre2024":("2006","2023"),"2022":("2022","2022")}
    def span(lo,hi):return max(0,d.searchsorted(pd.Timestamp(lo+"-01-01"))-1),d.searchsorted(pd.Timestamp(hi+"-12-31"),side="right")
    result=dict(status="OK",hashes=hashes,cash_source=cm,metrics=[],pairs=[],coverage=coverage,limits=["All samples seen. Common frozen R35 total requested stock exposure. Challenger selections lack R35 individual stops and sector filters. Cohort weights are pooled target weights, not segregated NAV. Annual cohorts initialized from actual previous calendar formation dates; monthly and quarterly refresh all stock weights at designated events, not individual lot trades. Gold uses prior-month vote, no cap. Missing quotes hypothetical settlement."])
    curves={}
    for k,w in eq.items():
        np.testing.assert_allclose(w.sum(axis=1),exp,atol=1e-12)
        active=w.any(axis=0);w0=w[:,active]
        force=monthly if any(v in k for v in ("monthly","stagger12")) else quarterly if any(v in k for v in ("quarterly","stagger4")) else annual
        n=w0.sum(axis=1);norm=np.divide(w0,n[:,None],out=np.zeros_like(w0),where=n[:,None]>0);hh=(norm*norm).sum(axis=1);eff=float(np.mean(1/hh[hh>0]))
        for g,frac in (("cash",np.zeros(len(d))),("vote",.5*flags["vote2"])):
            for bp,rec in ((10,1.),(30,1.),(10,0.)):
                nav,st,_,_=allocate(px[start:,active],gp[start:],w0,frac,force,monthly,bp,rec,cr[start:])
                mp={}
                for per,(lo,hi) in periods.items():
                    l,r=span(lo,hi);mp[per]=metric(nav[l:r],spy[start+l:start+r],d[l:r])
                result["metrics"].append(dict(model=k,gold=g,bp=bp,recovery=rec,periods=mp,effective_names=eff,**st))
                if bp==10 and rec==1:curves[k,g]=nav
        print("SLX09A_MODEL",k,flush=True)
    for (k,g),v in curves.items():
        if k=="R35":continue
        base="mix_annual_dual" if k.startswith("mix_") else "annual_dual"
        for b in sorted(set([base,"R35"])-{k}):
            ratio=pd.Series(np.log(v/curves[b,g]),index=d);by=ratio.diff().dropna().groupby(d[1:].year).sum()
            result["pairs"].append(dict(model=k,base=b,gold=g,annual_log=float(by.mean()),positive_years=int((by>0).sum()),bootstrap=bootstrap(ratio.resample("ME").last().diff().dropna())))
    (out/"slx09a.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX09A_RESULT "+json.dumps(result,separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
