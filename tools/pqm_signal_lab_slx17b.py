"""SLX17B: broad-market fundamental momentum, no price pre-screen.
Frozen rules; paired financial-coverage controls and independent capital mixes.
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
from pqm_signal_lab_slx14a import finite,rank
F1="cash_ttm_margin_change";F2="profit_ttm_change"
def picks_for(a,tier):
    # Common complete-case pool; no price screen. One share class per CIK, lexicographic label.
    pool=sorted([r for r in a if r["cik"] and all(finite(r["change"].get(k)) for k in (F1,F2)) and (tier=="broad" or r["level"] in ("primary","two_source"))],key=lambda r:r["ticker"])
    seen=set();u=[]
    for r in pool:
        if r["cik"] not in seen:seen.add(r["cik"]);u.append(r)
    pool=u
    raw_all=sorted(a,key=lambda r:(-r["mom"],r["ticker"]))[:20]
    # Gate uses all eligible security count, not only identified/covered observations.
    on=len(pool)>=.6*len(a)
    out={"raw_all":[r["ticker"] for r in raw_all],"SPY":["SPY"]}
    keys=("raw_matched","cash_margin","profit","joint","joint_price","divergence","joint_lowvol","lowvol")
    if not on:
        out.update({k:["SPY"] for k in keys});return out,dict(n=len(a),covered=len(pool),active=False)
    q1=rank(pool,lambda r:r["change"][F1]);q2=rank(pool,lambda r:r["change"][F2]);m=rank(pool,lambda r:r["mom"]);l=rank(pool,lambda r:-r["vol"])
    q={r["ticker"]:(q1[r["ticker"]]+q2[r["ticker"]])/2 for r in pool}
    score={"raw_matched":m,"cash_margin":q1,"profit":q2,"joint":q,"joint_price":{k:.5*q[k]+.5*m[k] for k in q},"divergence":{k:q[k]-m[k] for k in q},"joint_lowvol":{k:.5*q[k]+.5*l[k] for k in q},"lowvol":l}
    for k,s in score.items():out[k]=sorted(s,key=lambda x:(-s[x],x))[:20]
    assert all(len(v)==20 for k,v in out.items() if k!="SPY")
    return out,dict(n=len(a),covered=len(pool),active=True)
def combine(x,y,annual,bp):
    x0,y0=7500.,2500.;v=[10000.];fee=0.
    for i in range(1,len(x)):
        x0*=x[i]/x[i-1];y0*=y[i]/y[i-1]
        if annual[i]:
            total=x0+y0;move=abs(y0-.25*total);f=2*bp/10000*move;total-=f
            x0=.75*total;y0=.25*total;fee+=f
        v.append(x0+y0)
    return np.array(v),fee
def main():
    p=argparse.ArgumentParser()
    for k in ("root","panel","bridge","targets","out"):p.add_argument("--"+k,required=True)
    p.add_argument("--tier",choices=("broad","strict"),required=True);a=p.parse_args();tests()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    packets=[json.loads((Path(a.panel)/f"slx17a-{i}"/"panel.json").read_text()) for i in range(8)]
    assert len({z["identity_sha256"] for z in packets})==1
    rows=[r for z in packets for r in z["rows"]];assert len(rows)==8503 and len({(r["date"],r["ticker"]) for r in rows})==8503
    acc=[r for z in packets for r in z["access"]];assert len(acc)==779 and len({r["cik"] for r in acc})==779
    # No silently incomplete run on access restriction.
    assert all(not r["status"].startswith("NOT_ATTEMPTED") for r in acc)
    dates,names,px,spy,m,hashes=load(a.root);f,meta=load_bridge(a.bridge);t,tm=decode_targets(a.targets,a.bridge)
    ds=dates[dates>=pd.Timestamp("1999-12-31")];assert np.array_equal(ds.to_numpy(dtype="datetime64[ns]"),f.index.to_numpy(dtype="datetime64[ns]"))
    ix={k:i for i,k in enumerate(names)};start=dates.get_loc(pd.Timestamp("2009-12-31"));d=dates[start:]
    cr,cm=cash_series(dates,out);assert np.isfinite(cr[start:]).all()
    with duckdb.connect(":memory:") as c:
        c.read_parquet(str(Path(a.root)/"data/prices.parquet")).create_view("p")
        q=c.execute("SELECT date,adj_close FROM p WHERE ticker='GLD' AND isfinite(adj_close) AND adj_close>0 AND coalesce(source,'')<>'carried-patch' ORDER BY date").df()
    q.date=pd.to_datetime(q.date);gp=q.set_index("date").adj_close.reindex(dates).to_numpy()
    flags,monthly=daily_flags(gp,dates,start);annual=monthly&np.r_[False,d.month[:-1]==12]
    picks={};coverage=[]
    for y in range(2009,2026):
        a0=[r for r in rows if r["year"]==y];t0=pd.Timestamp(a0[0]["date"]);j=dates.get_loc(t0)
        ids=m[m.date==t0].col_id.to_numpy(int);q=px[j-252:j+1,ids];ok=np.isfinite(q).all(axis=0);ids=ids[ok];q=q[:,ok]
        assert set(names[i] for i in ids)=={r["ticker"] for r in a0}
        for r in a0:
            i=ix[r["ticker"]];z=px[j-252:j+1,i];r["mom"]=float(z[-1]/z[0]-1);r["vol"]=float(np.std(np.diff(np.log(z)),ddof=1)*np.sqrt(252))
        pick,stat=picks_for(a0,a.tier)
        picks[y]=pick;coverage.append(dict(year=y,**stat,counts={k:sum(finite(r["change"].get(k)) for r in a0) for k in (F1,F2)},picks=pick))
    used=sorted(set(ix[k] for k in t.ticker)|{ix[k] for y,z in picks.items() if y<=2024 for p in z.values() for k in p});u={i:j for j,i in enumerate(used)}
    champ=np.zeros((len(ds),len(used)))
    for r in t.itertuples(index=False):champ[ds.get_loc(pd.Timestamp(r.date))+1,u[ix[r.ticker]]]=r.w
    np.testing.assert_allclose(champ[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],atol=1e-12,rtol=0)
    cw=champ[ds.get_loc(d[0]):].copy();cw[0]=0;del champ
    models={"R35":cw}
    for k in picks[2009]:
        w=np.zeros_like(cw)
        for i in range(1,len(d)):
            y=d[i].year-1
            z=picks[y][k];w[i,[u[ix[t]] for t in z]]=1/len(z)
        np.testing.assert_allclose(w[1:].sum(axis=1),1,atol=1e-12);models[k]=w
    # Verified prior cash terms only, all other gaps remain hypothetical.
    audit=json.loads(Path("evidence/slx15d_exit_audit_20261212.json").read_text())["result"]["rows"]
    cash=json.loads(Path("evidence/slx15d_primary_cash_terms_20261212.json").read_text())["cases"];verified={}
    for x in cash:
        e=next(r for r in audit if r["ticker"]==x["ticker"] and r["last"]==x["last"]);i=dates.get_loc(pd.Timestamp(e["gap"]))-start;col=ix[e["ticker"]]
        if col in u:verified.setdefault(i,[]).append((u[col],x["cash"]/x["raw_close"]))
    curves={};metrics=[];pairs=[]
    periods={"full":("2010","2025"),"early":("2010","2016"),"late":("2017","2025"),"pre2024":("2010","2023"),"2022":("2022","2022")}
    def record(k,sc,nav,st):
        mp={}
        for lab,(lo,hi) in periods.items():
            l=max(0,d.searchsorted(pd.Timestamp(lo+"-01-01"))-1);r=d.searchsorted(pd.Timestamp(hi+"-12-31"),side="right")
            mp[lab]=metric(nav[l:r],spy[start+l:start+r],d[l:r])
        curves[k,sc]=nav;metrics.append(dict(model=k,scenario=sc,periods=mp,**st))
    scenarios=(("primary",10,1.),("cost30",30,1.),("unresolved_zero",10,0.))
    for k,w in models.items():
        active=w.any(axis=0);p0=px[start:,used][:,active];w0=w[:,active];loc={j:i for i,j in enumerate(np.flatnonzero(active))}
        vv={i:[(loc[j],v) for j,v in z if j in loc] for i,z in verified.items()}
        frac=.5*flags["vote2"] if k=="R35" else np.zeros(len(d))
        for sc,bp,rec in scenarios:
            nav,st,_,_=allocate_verified(p0,gp[start:],w0,frac,annual,monthly,bp,rec,cr[start:],verified=vv)
            record(k,sc,nav,st)
        print("SLX17B_MODEL",a.tier,k,flush=True)
    for k in models:
        if k=="R35":continue
        for sc,bp,_ in scenarios:
            x=curves["R35",sc];y=curves[k,sc];nav,fee=combine(x,y,annual,bp)
            corr=float(np.corrcoef(pd.Series(x,index=d).resample("ME").last().pct_change().dropna(),pd.Series(y,index=d).resample("ME").last().pct_change().dropna())[0,1])
            record("mix_"+k,sc,nav,dict(monthly_corr=corr,transfer_fee=fee))
    for (k,sc),v in curves.items():
        if k in ("R35","SPY"):continue
        bases=["R35","mix_SPY","mix_raw_matched"] if k.startswith("mix_") else ["SPY","raw_matched"]
        for b in sorted(set(bases)-{k}):
            ratio=pd.Series(np.log(v/curves[b,sc]),index=d);by=ratio.diff().dropna().groupby(d[1:].year).sum()
            pairs.append(dict(model=k,base=b,scenario=sc,annual_log=float(by.mean()),wins=int((by>0).sum()),bootstrap=bootstrap(ratio.resample("ME").last().diff().dropna()) if sc=="primary" else []))
    res=dict(tier=a.tier,identity_sha256=packets[0]["identity_sha256"],access_ok=sum(r["status"]=="OK" for r in acc),coverage=coverage,metrics=metrics,pairs=pairs,limits=["All history seen. Full price eligible SP500, no momentum prefilter. Both factors must exist in common pool; at least 60% of all eligible securities after one issuer per CIK, otherwise SPY fallback for every matched arm. 20 equal-weight names, annual formation, no sector neutralization, no valuation data. Divergence ranks fundamental minus price momentum, not valuation. R35 target proxy, separate 75/25 capital. Unverified exits last mark or zero; six prior cash events only. No tax. No independent OOS."])
    (out/"result.json").write_text(json.dumps(res,indent=2,allow_nan=False));pd.DataFrame({"__".join(k):v for k,v in curves.items()},index=d).to_csv(out/"nav.csv.gz",compression="gzip")
    print("SLX17B_RESULT "+json.dumps(res,separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
