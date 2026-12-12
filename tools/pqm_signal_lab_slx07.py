"""SLX07: long-cycle gold signal and frozen equity/uncapped gold stress.
Research only, no production references written. All dates seen.
Monthly average gold is a proxy, not a fill. Monthly signal t-2 for return t.
Daily signal at T close, target at next session close, reserve-only execution.
Stress paths recompute signals from stressed observations, never actual future.
"""
import argparse, json, io, csv, zipfile, urllib.request, hashlib, re
from pathlib import Path
import numpy as np,pandas as pd

ROOT=Path(__file__).resolve().parents[1]
PERIODS={"full":("1973-01","2025-12"),"bear":("1980-01","1999-12"),"post2000":("2000-01","2025-12"),"2012_18":("2012-01","2018-12"),"pre2024":("1973-01","2023-12")}
def metric_month(r):
    x=np.r_[1.,np.cumprod(1+np.asarray(r))]
    return dict(cagr=float(x[-1]**(12/len(r))-1),mdd=float(np.min(x/np.maximum.accumulate(x)-1)),vol=float(np.std(r,ddof=1)*np.sqrt(12)),n=len(r))
def month_flags(p):
    p=pd.Series(p);ma=p>p.rolling(10).mean();m6=p>p.shift(6);m12=p>p.shift(12);dd=p/p.rolling(12).max()-1
    vote=ma.astype(int)+m6.astype(int)+m12.astype(int)>=2
    h=False;hs=[]
    for a,b,c in zip(ma,m6,dd):
        if h and (not a or c<=-.15):h=False
        elif not h and a and b and c>-.15:h=True
        hs.append(h)
    return {"fixed":np.ones(len(p)),"ma10":ma.to_numpy(float),"mom12":m12.to_numpy(float),"vote2":vote.to_numpy(float),"ma_dd":(ma&(dd>-.15)).to_numpy(float),"hysteresis":np.array(hs,float),"cash":np.zeros(len(p))}
def riskfree():
    url="https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_CSV.zip"
    raw=urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"PQM Signal Lab academic research"}),timeout=25).read()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        n=[x for x in z.namelist() if x.lower().endswith(".csv")];assert len(n)==1
        lines=z.read(n[0]).decode("utf-8-sig",errors="replace").splitlines()
    rows=[];started=False
    for i,l in enumerate(lines):
        v=next(csv.reader([l]));tag=v[0].strip() if v else ""
        if re.fullmatch(r"\d{6}",tag):
            if not started:assert [x.strip() for x in next(csv.reader([lines[i-1]]))][-1]=="RF";started=True
            rows.append((pd.Period(tag[:4]+"-"+tag[4:],freq="M"),float(v[-1])/100))
        elif started:break
    s=pd.Series(dict(rows)).sort_index()
    assert s.index.is_unique and len(s.loc["1971-09":"2025-12"])==652
    return s,dict(url=url,sha256=hashlib.sha256(raw).hexdigest())
def month_run(out):
    g=pd.read_csv(ROOT/"evidence/inputs/pink_sheet_gold_monthly_1971_2025.csv");p=g.Price.to_numpy(float)
    idx=pd.PeriodIndex(g.Date,freq="M");assert len(p)==652 and np.all(p>0) and idx.equals(pd.period_range("1971-09","2025-12",freq="M"))
    f=month_flags(p);rf,meta=riskfree();cash=rf.reindex(idx).to_numpy();assert np.isfinite(cash).all()
    res=[]
    for cashlabel,cr in (("actual_RF",cash),("fixed3",np.full(len(p),1.03**(1/12)-1))):
        for cost in (.001,.003):
            for fraction in (.5,1.):
                for delay in (2,3):
                    for model,v in f.items():
                        w=0.;rets=[];weights=[];turn=[]
                        for i in range(15,len(p)):
                            tgt=fraction*v[i-delay];tr=abs(tgt-w);gr=p[i]/p[i-1]-1
                            gross=1+tgt*gr+(1-tgt)*cr[i];assert gross>0
                            rets.append((1-cost*tr)*gross-1);w=tgt*(1+gr)/gross;weights.append(tgt);turn.append(tr)
                        rs=pd.Series(rets,index=idx[15:]);ws=pd.Series(weights,index=rs.index);ts=pd.Series(turn,index=rs.index)
                        assert rs.index[0]==pd.Period("1972-12","M")
                        for lab,(lo,hi) in PERIODS.items():
                            q=rs.loc[lo:hi];res.append(dict(cash=cashlabel,cost=cost,fraction=fraction,delay=delay,model=model,period=lab,**metric_month(q),mean_gold=float(ws.loc[lo:hi].mean()),turnover_annual=float(ts.loc[lo:hi].mean()*12)))
    result=dict(status="OK",source=meta,gold_sha256=hashlib.sha256((ROOT/"evidence/inputs/pink_sheet_gold_monthly_1971_2025.csv").read_bytes()).hexdigest(),metrics=res,limits=["Monthly average proxy, not tradeable prices; one or two full month extra delays; risk-free total return series not a money fund; approximate transaction drag on pre-return weight change; all history seen."])
    (out/"slx07_monthly.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX07_MONTHLY "+json.dumps(result,separators=(",",":"),allow_nan=False),flush=True)
def daily_flags(p,dates,start):
    d=dates[start:];mo=d.to_period("M");wk=d.to_period("W-FRI")
    monthlast=np.r_[mo[1:]!=mo[:-1],True];weeklast=np.r_[wk[1:]!=wk[:-1],True]
    flags={k:np.zeros(len(d)) for k in ("ma200","vote2","weekly_ma200")};ma=vote=weekly=False
    for i in range(len(d)-1):
        j=start+i
        a=p[j]>p[j-199:j+1].mean();b=p[j]>p[j-126];c=p[j]>p[j-252]
        if i==0 or monthlast[i]:ma=a;vote=int(a)+int(b)+int(c)>=2
        if i==0 or weeklast[i]:weekly=a
        flags["ma200"][i+1]=ma;flags["vote2"][i+1]=vote;flags["weekly_ma200"][i+1]=weekly
    return flags,np.r_[False,monthlast[:-1]]
def daily_run(a,out):
    import duckdb
    from pqm_signal_lab_sl04a import load
    from pqm_signal_lab_sl02b import load_bridge
    from pqm_signal_lab_sl03b2 import decode_targets
    from pqm_signal_lab_sl04b3b4 import metric
    from pqm_signal_lab_slx03c2 import cash_series
    from pqm_signal_lab_slx03e import allocate,tests
    from pqm_signal_lab_slx04 import features
    tests()
    dates,names,px,spy,m,hashes=load(a.root);f,meta=load_bridge(a.bridge);t,tm=decode_targets(a.targets,a.bridge)
    ds=dates[dates>=pd.Timestamp("1999-12-31")]
    assert len(ds)==6540 and np.array_equal(ds.to_numpy(dtype="datetime64[ns]"),f.index.to_numpy(dtype="datetime64[ns]"))
    with duckdb.connect(":memory:") as c:
        c.read_parquet(str(Path(a.root)/"data/prices.parquet")).create_view("p")
        q=c.execute("SELECT date,adj_close FROM p WHERE ticker='GLD' AND isfinite(adj_close) AND adj_close>0 AND coalesce(source,'')<>'carried-patch' ORDER BY date").df()
    q.date=pd.to_datetime(q.date);assert q.date.is_unique
    gp=q.set_index("date").adj_close.reindex(dates).to_numpy()
    start=dates.get_loc(pd.Timestamp("2005-12-30"));d=dates[start:]
    assert np.isfinite(gp[start-252:]).all()
    cr,cm=cash_series(dates,out);assert np.isfinite(cr[start-252:]).all()
    ix={k:i for i,k in enumerate(names)};champ=np.zeros((len(ds),len(names)))
    for r in t.itertuples(index=False):champ[ds.get_loc(pd.Timestamp(r.date))+1,ix[r.ticker]]=r.w
    np.testing.assert_allclose(champ[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],atol=1e-12,rtol=0)
    cw=champ[ds.get_loc(d[0]):].copy();cw[0]=0;del champ
    annual,_,_,monthly,_,sel=features(dates,names,px,spy,m,start)
    assert len(sel)==20
    eq={"R35":cw,"raw6m25":.75*cw+.25*annual["raw6m"]*cw.sum(axis=1)[:,None]}
    del annual
    zero=np.zeros(len(d));one=np.r_[0.,np.ones(len(d)-1)]
    force=monthly&np.r_[False,d.month[:-1]==12]
    n=len(d)-1;actual=gp[start:];real=float((actual[-1]/actual[0])**(252/n)-1)
    paths={"actual":actual}
    for lab,tgt in (("flat",0.),("bear_drift",-.042691890473025795)):
        paths[lab]=actual*np.exp((np.log1p(tgt)-np.log1p(real))/252*np.arange(len(d)))
    h=pd.read_csv(ROOT/"evidence/inputs/pink_sheet_gold_monthly_1971_2025.csv").set_index("Date").Price.loc["1979-12":"1999-12"]
    assert len(h)==241
    lr=np.diff(np.log(h.to_numpy()));mo=d[1:].to_period("M");unique=mo.unique();assert len(unique)==240
    steps=np.zeros(n)
    for i,m0 in enumerate(unique):mask=mo==m0;steps[mask]=lr[i]/mask.sum()
    paths["transplant_1980_1999"]=actual[0]*np.r_[1.,np.exp(np.cumsum(steps))]
    periods={"full":("2006","2025"),"pre2024":("2006","2023"),"early":("2006","2011"),"mid":("2012","2018"),"late":("2019","2023"),"recent":("2024","2025")}
    def span(lo,hi):return max(0,d.searchsorted(pd.Timestamp(lo+"-01-01"))-1),d.searchsorted(pd.Timestamp(hi+"-12-31"),side="right")
    result=dict(status="OK",hashes=hashes,cash_source=cm,metrics=[],limits=["Frozen R35 target proxy, not production RSI70. 2006-25 seen sample. Synthetic paths use actual pre-2006 warmup and smoothed monthly returns for transplant. All signal flags recomputed on path; cap trade-time only; G5 core is strategic target and not subject to tactical stop."])
    for k,p in paths.items():
        full=gp.copy();full[start:]=p;flags,mo=daily_flags(full,dates,start);np.testing.assert_array_equal(mo,monthly)
        alt=full.copy();cut=start+400;alt[cut+1:]*=1.6
        altered,_=daily_flags(alt,dates,start)
        for x in flags:np.testing.assert_array_equal(flags[x][:cut-start+2],altered[x][:cut-start+2])
        models={"G0":(1,0,zero,1),"G4":(1,0,.5*one,1),"G5":(.9,.1,.25*one,.2)}
        for label,v in flags.items():models["G4_"+label]=(1,0,.5*v,1)
        models["G5_ma200"]=(.9,.1,.25*flags["ma200"],.2)
        models["G5_vote2"]=(.9,.1,.25*flags["vote2"],.2)
        for ek,w in eq.items():
            for g,(scale,floor,frac,cap) in models.items():
                if k!="actual" and g=="G0":continue
                w0=w*scale;active=w0.any(axis=0);w0=w0[:,active]
                for bp in (10,30):
                    nav,st,_,_=allocate(px[start:,active],p,w0,frac,force,monthly,bp,1.,cr[start:],floor,cap)
                    mp={}
                    for lab,(lo,hi) in periods.items():
                        if k!="actual" and lab!="full":continue
                        l,r=span(lo,hi);mp[lab]=metric(nav[l:r],spy[start+l:start+r],d[l:r])
                    result["metrics"].append(dict(path=k,equity=ek,gold=g,bp=bp,periods=mp,**st))
                print("SLX07_DAILY_MODEL",k,ek,g,flush=True)
    (out/"slx07_daily.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX07_DAILY "+json.dumps(result,separators=(",",":"),allow_nan=False),flush=True)
def selftest():
    p=np.exp(np.arange(70)*.01);f=month_flags(p);q=p.copy();q[40:]*=.1;f2=month_flags(q)
    for k in f:np.testing.assert_array_equal(f[k][:40],f2[k][:40])
    dates=pd.bdate_range("2000-01-01",periods=650);p=np.exp(np.arange(650)*.001)
    a,_=daily_flags(p,dates,300);q=p.copy();q[401:]*=.1;b,_=daily_flags(q,dates,300)
    for k in a:np.testing.assert_array_equal(a[k][:102],b[k][:102])
    print("PASS SLX07 no-future prefix tests",flush=True)
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--mode",choices=["monthly","daily","selftest"],required=True)
    for k in ("root","bridge","targets","out"):ap.add_argument("--"+k)
    a=ap.parse_args();selftest()
    if a.mode!="selftest":
        out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
        if a.mode=="monthly":month_run(out)
        else:daily_run(a,out)
