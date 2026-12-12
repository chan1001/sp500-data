"""SLX04: multi-layer equity and cross-asset factorial, fixed research hypotheses.
PIT SP500, 2006-25, same frozen R35 requested exposure on annual stock
challengers. Price features only, not fundamentals. T-close/T+1-close.
Market breadth and realized volatility are additional monthly risk overlays,
not changes to frozen production. Six golden architecture arms on original
and predefined integrated model; no post-hoc winner selection. Cash accrual
and reserve-only trades from SLX03E. No leverage; seen sample.
"""
import argparse,json
from pathlib import Path
import duckdb,numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_sl04b3b4 import metric,bootstrap
from pqm_signal_lab_slx03c2 import cash_series
from pqm_signal_lab_slx03e import allocate,tests
def factors(p):
    raw=p[-1]/p[0]-1
    r6=p[-1]/p[-127]-1
    vol=np.std(np.diff(np.log(p),axis=0),axis=0,ddof=1)*np.sqrt(252)
    rank=lambda x:pd.Series(x).rank(pct=True,method="average").to_numpy()
    return raw,r6,vol,(rank(raw)+rank(r6))/2
def select(p,cols):
    raw,r6,vol,multi=factors(p)
    # Fixed top30 raw momentum universe for all incremental screens.
    top=np.lexsort((cols,-raw))[:30]
    rank=lambda x:pd.Series(x).rank(pct=True,method="average").to_numpy()
    score_raw=rank(raw[top]);score6=rank(r6[top]);scorevol=rank(-vol[top])
    scores={"raw":score_raw,"raw6m":(score_raw+score6)/2,
            "rawvol":(score_raw+scorevol)/2,"blend":(score_raw+score6+scorevol)/3}
    return {k:cols[top[np.lexsort((cols[top],-v))[:6]]] for k,v in scores.items()}
def features(dates,names,px,spy,m,start,stop=None):
    d=dates[start:stop];c=len(names)
    mo=d.to_period("M");last=np.r_[mo[1:]!=mo[:-1],True]
    monthly=np.r_[False,last[:-1]]
    groups={pd.Timestamp(t):g.col_id.to_numpy(int) for t,g in m.groupby("date")}
    breadth=np.ones(len(d));vol=np.zeros(len(d));annual={k:np.zeros((len(d),c)) for k in ("raw","raw6m","rawvol","blend")}
    state={k:np.zeros(c) for k in annual};coverage=[];selections=[];br=1.;vv=0.
    for i,t in enumerate(d[:-1]):
        if last[i]:
            j=start+i;cols=groups[t];p=px[j-252:j+1,cols];valid=np.isfinite(p).all(axis=0);cols=cols[valid];p=p[:,valid]
            assert len(cols)>=100
            br=float(np.mean(p[-1]>p[-200:].mean(axis=0)))
            vv=float(np.std(np.diff(np.log(spy[j-63:j+1])),ddof=1)*np.sqrt(252))
            coverage.append(dict(date=str(t.date()),eligible=len(cols),members=int(len(valid)),breadth=br,vol=vv))
            if t.month==12:
                pick=select(p,cols)
                for k,z in pick.items():
                    state[k]=np.zeros(c);state[k][z]=1/6
                selections.append(dict(date=str(t.date()),**{k:[names[x] for x in z] for k,z in pick.items()}))
        breadth[i+1]=br;vol[i+1]=vv
        for k in annual:annual[k][i+1]=state[k]
    return annual,breadth,vol,monthly,coverage,selections
def selftest():
    tests()
    p=np.exp(np.arange(253)[:,None]*np.arange(1,41)[None,:]/10000)
    z=select(p,np.arange(40))
    assert set(z["raw"])==set(range(34,40))
    assert all(len(set(v))==6 for v in z.values())
    print("PASS fixed ranks and six unique slots")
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
    # Actual prefix perturbation (future price perturbations cannot change earlier output).
    cut=500;end=start+cut+3
    pp=px[:end].copy();ss=spy[:end].copy()
    a1,b1,v1,_,_,_=features(dates,names,pp,ss,m,start,end)
    pp[start+cut+1:]*=1.4;ss[start+cut+1:]*=.8
    a2,b2,v2,_,_,_=features(dates,names,pp,ss,m,start,end)
    for k in a1:np.testing.assert_array_equal(a1[k][:cut+2],a2[k][:cut+2])
    np.testing.assert_array_equal(b1[:cut+2],b2[:cut+2]);np.testing.assert_array_equal(v1[:cut+2],v2[:cut+2])
    del a1,a2,pp,ss
    # Breadth and volatility flags; 50% cut per failed criterion, capped at
    # one cut for OR; AND requires both. No fitted thresholds.
    b=breadth<.45;v=vol>.25
    overlays={"breadth":1-.5*b,"vol":1-.5*v,"or":1-.5*(b|v),"and":1-.5*(b&v)}
    exp=cw.sum(axis=1)
    eq={"R35":cw}
    for k,x in overlays.items():eq["R35_"+k]=cw*x[:,None]
    for k,z in annual.items():eq["annual_"+k]=z*exp[:,None]
    # Predefined integrated challenger and its component ablations.
    eq["integrated"]=eq["annual_blend"]*overlays["and"][:,None]
    eq["raw_and"]=eq["annual_raw"]*overlays["and"][:,None]
    eq["ensemble"]=.75*cw+.25*eq["annual_blend"]
    zero=np.zeros(len(d));one=np.r_[0.,np.ones(len(d)-1)]
    gold={"G0":(1,0,zero,1),"G1":(.9,.1,zero,.1),"G2":(1,0,.5*one,.2),
          "G3":(.95,.05,.25*one,.2),"G4":(1,0,.5*one,1),"G5":(.9,.1,.25*one,.2)}
    models=[(k,"G0") for k in eq]+[(k,g) for k in ("R35","integrated","ensemble") for g in gold if g!="G0"]
    force=monthly & np.r_[False,d.month[:-1]==12]
    periods={"full":("2006","2025"),"early":("2006","2011"),"mid":("2012","2018"),"late":("2019","2023"),"recent":("2024","2025"),"pre2024":("2006","2023"),"2022":("2022","2022")}
    def span(lo,hi):return max(0,d.searchsorted(pd.Timestamp(lo+"-01-01"))-1),d.searchsorted(pd.Timestamp(hi+"-12-31"),side="right")
    result=dict(status="EXPLORATORY_MULTILAYER_FACTORIAL",hashes=hashes,cash_source=cm,fixture_sha=meta["summary"]["fixture_sha256"],
        coverage_min=float(min(x["eligible"]/x["members"] for x in cov)),selection=sel,flags=dict(breadth=float(b.mean()),vol=float(v.mean()),both=float((b&v).mean()),either=float((b|v).mean()),corr=float(np.corrcoef(b.astype(float),v.astype(float))[0,1])),
        metrics=[],pairs=[],limits=["R35 is frozen requested-weight proxy, not actual RSI70 candidate NAV. Same original requested exposure on annual challengers; no original sector restriction or individual overlays beyond aggregate exposure. Thus equity architecture comparison, not pure factor attribution vs R35.",
        "Annual rank screens are price-only, common top30 raw universe, no PIT fundamentals. Additional overlays can add stock trades and duplicate existing risk logic.",
        "Gold cap trade-time only; strategic core may not attain target if reserve insufficient. Cash rate proxy; hypothetical missing quote recovery. All sample seen, no independent or multiplicity-adjusted inference."])
    curves={}
    for k,g in models:
        scale,floor,frac,cap=gold[g];w=eq[k]*scale;active=w.any(axis=0);w=w[:,active]
        for tag,bp,rec in (("primary",10,1.),("cost30",30,1.),("recovery0",10,0.)):
            nav,st,_,_=allocate(px[start:,active],gp[start:],w,frac,force,monthly,bp,rec,cr[start:],floor,cap)
            curves[k,g,tag]=nav;mp={}
            for label,(lo,hi) in periods.items():
                l,r=span(lo,hi);mp[label]=metric(nav[l:r],spy[start+l:start+r],d[l:r])
            result["metrics"].append(dict(equity=k,gold=g,scenario=tag,periods=mp,mean_stock_target=float(w.sum(axis=1).mean()),**st))
        print("SLX04_MODEL",k,g,flush=True)
    comparisons=[]
    for k,g in models:
        if (k,g)!=("R35","G0"):comparisons.append((k,g,"R35","G0"))
        if g!="G0":
            comparisons.append((k,g,k,"G0"))
            if k!="R35":comparisons.append((k,g,"R35",g))
    for k in ("annual_raw6m","annual_rawvol","annual_blend"):comparisons.append((k,"G0","annual_raw","G0"))
    for k in ("annual_raw6m","annual_rawvol"):comparisons.append(("annual_blend","G0",k,"G0"))
    comparisons += [("integrated","G0","annual_blend","G0"),("integrated","G0","raw_and","G0"),("raw_and","G0","annual_raw","G0"),("R35_and","G0","R35_breadth","G0"),("R35_and","G0","R35_vol","G0")]
    for k,g,bk,bg in sorted(set(comparisons)):
        for tag in ("primary","cost30","recovery0"):
            ratio=pd.Series(np.log(curves[k,g,tag]/curves[bk,bg,tag]),index=d)
            by=ratio.diff().dropna().groupby(d[1:].year).sum()
            result["pairs"].append(dict(equity=k,gold=g,base_equity=bk,base_gold=bg,scenario=tag,annual_log=float(by.mean()),positive_years=int((by>0).sum()),bootstrap=bootstrap(ratio.resample("ME").last().diff().dropna()) if tag=="primary" else []))
    pd.DataFrame({"__".join(k):v for k,v in curves.items()},index=d).to_csv(out/"slx04_nav.csv.gz",compression="gzip")
    (out/"slx04.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX04_RESULT "+json.dumps(result,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
