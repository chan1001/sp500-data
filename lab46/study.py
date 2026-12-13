"""SLX46 official par curve source, one request, fixed historical diagnostics."""
import sys,io,json,datetime as dt,hashlib,urllib.request
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_slx03c2 import replay,cash_series,tests
from breadth import build
out=Path("lab46/results");out.mkdir(parents=True,exist_ok=True)
url="https://home.treasury.gov/system/files/276/yield-curve-rates-1990-2024.csv"
r=dict(url=url,utc=dt.datetime.now(dt.timezone.utc).isoformat())
res=dict(source=r,status="not_admitted")
try:
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"PQM public research data"}),timeout=25) as f:raw=f.read(5000001)
    assert 0<len(raw)<=5000000
    (out/"treasury.csv").write_bytes(raw)
    r.update(sha256=hashlib.sha256(raw).hexdigest(),size=len(raw))
    a=pd.read_csv(io.BytesIO(raw));a.columns=[str(x).strip() for x in a.columns]
    r["header"]=list(a.columns)
    assert {"Date","3 Mo","10 Yr"}<=set(a)
    a["date"]=pd.to_datetime(a.Date,format="mixed")
    assert a.date.is_unique and a.date.min().year==1990 and a.date.max().year==2024
    for k in ["3 Mo","10 Yr"]:a[k]=pd.to_numeric(a[k],errors="coerce")
    a=a.set_index("date").sort_index()
    r.update(status="parsed",n=len(a),start=str(a.index.min().date()),end=str(a.index.max().date()))
    x=a[["3 Mo","10 Yr"]].dropna()
    assert np.isfinite(x).all().all() and (x.abs()<100).all().all()
    x["spread"]=x["10 Yr"]-x["3 Mo"]
    def get(t):
        z=x.loc[:t]
        if len(z)==0 or (t-z.index[-1]).days>10:return None
        return dict(observation=str(z.index[-1].date()),spread=float(z.spread.iloc[-1]),short=float(z["3 Mo"].iloc[-1]),long=float(z["10 Yr"].iloc[-1]))
    def metric(nav):
        rr=nav[1:]/nav[:-1]-1
        return dict(cagr=float((nav[-1]/nav[0])**(252/len(rr))-1),mdd=float((nav/np.maximum.accumulate(nav)-1).min()),vol=float(rr.std(ddof=1)*np.sqrt(252)),sharpe_zero=float(rr.mean()/rr.std(ddof=1)*np.sqrt(252)))
    # Independent annual diagnostic, same fixed proxy reserve budget as SLX45.
    annual=pd.read_csv("lab28/common.csv")
    annual=annual[annual.year.between(1991,2024)].copy()
    qq=[get(pd.Timestamp(int(y)-1,12,24)) for y in annual.year]
    assert all(z is not None for z in qq)
    annual=annual.reset_index(drop=True).join(pd.DataFrame(qq))
    annual["flag"]=annual.spread<0
    w=np.where(annual.flag,.3,.6)
    s=annual.sp500_tr;b=annual.ust10_model;g=annual.gold_price;c=annual.bill3m_proxy
    annual["dynamic"]=w*s+.3*b+.1*g+(.6-w)*c
    annual["static"]=.6*s+.3*b+.1*g
    annual["matched"]=w.mean()*s+.3*b+.1*g+(.6-w.mean())*c
    def am(y):
        z=np.r_[1,np.cumprod(1+y)]
        return dict(cagr=float(z[-1]**(1/len(y))-1),mdd=float((z/np.maximum.accumulate(z)-1).min()),vol=float(y.std(ddof=1)))
    res["annual"]=dict(metrics={k:am(annual[k]) for k in ("dynamic","static","matched")},mean_stock=float(w.mean()),conditions={str(v):dict(n=len(z),years=z.year.tolist(),stock_cash=float((z.sp500_tr-z.bill3m_proxy).mean()),gold_cash=float((z.gold_price-z.bill3m_proxy).mean())) for v,z in annual.groupby("flag")})
    annual.to_csv(out/"annual.csv",index=False)
    tests()
    dates,names,px,spy,m,h=load(sys.argv[1])
    start=dates.get_loc(pd.Timestamp("2009-12-31"))
    end=dates.searchsorted(pd.Timestamp("2024-12-31"),side="right")
    dates=dates[:end];px=px[:end];spy=spy[:end];d=dates[start:]
    cash,_=cash_series(dates,out);cash=cash[start:]
    breadth,monthly,br=build(dates,px,spy,m,start)
    del px
    sig=d[np.flatnonzero(monthly)-1]
    assert len(sig)==180
    q=[]
    for t in sig:
        lag=dates[dates.get_loc(t)-5]
        z=get(lag)
        assert z is not None
        q.append(dict(date=t,lag=str(lag.date()),**z))
    q=pd.DataFrame(q);q["flag"]=q.spread<0
    q.to_csv(out/"formations.csv",index=False)
    z=np.zeros(len(d))
    for row in q.itertuples():
        j=d.get_loc(row.date)+1;z[j:]=.5 if row.flag else 1.
    arms={"SPY":np.r_[0.,np.ones(len(d)-1)],"MA200":breadth["spy200"].copy(),"inversion":z,"MA200+inversion":breadth["spy200"]*z}
    for k in list(arms):arms[k][0]=0
    for k in list(arms):
        if k!="SPY":arms["const_"+k]=np.r_[0.,np.full(len(d)-1,arms[k][1:].mean())]
    old=pd.read_csv("lab34/results/nav.csv.gz",index_col=0,parse_dates=True).loc[d]
    curves={};metrics=[];pairs=[]
    periods={"full":(2010,2024),"early":(2010,2016),"late":(2017,2024)}
    def segment(nav,lo,hi):
        l=max(0,d.searchsorted(pd.Timestamp(f"{lo}-01-01"))-1);r=d.searchsorted(pd.Timestamp(f"{hi}-12-31"),side="right")
        return nav[l:r]
    parity={}
    for bp in (10,30):
        for k,w in arms.items():
            nav,st=replay(spy[start:,None],w[:,None],monthly,bp,1.,cash)
            curves[k,bp]=nav
            if k in ("SPY","MA200"):
                prev=old[f"{k}__{bp}"].to_numpy()
                np.testing.assert_allclose(nav,prev,rtol=1e-11,atol=1e-7)
                parity[f"{k}__{bp}"]=float(abs(nav-prev).max())
            metrics.append(dict(arm=k,bp=bp,mean_target=float(w[1:].mean()),turnover=st["turnover"],periods={a:metric(segment(nav,*b)) for a,b in periods.items()}))
        for k in ("inversion","MA200+inversion"):
            for base in (("SPY" if k=="inversion" else "MA200"),"const_"+k):
                y=pd.Series(np.diff(np.log(curves[k,bp]/curves[base,bp])),index=d[1:]).groupby(d[1:].year).sum()
                pairs.append(dict(arm=k,base=base,bp=bp,mean=float(y.mean()),wins=int((y>1e-12).sum()),dropbest2=float(y.sort_values().iloc[:-2].mean()),early=float(y.loc[2010:2016].mean()),late=float(y.loc[2017:2024].mean())))
    pd.DataFrame({f"{k}__{bp}":v for (k,bp),v in curves.items()},index=d).to_csv(out/"nav.csv.gz",compression={"method":"gzip","mtime":0})
    res.update(status="historical_diagnostic",coverage=len(q),flags=int(q.flag.sum()),metrics=metrics,pairs=pairs,parity=parity)
except Exception as e:
    res["error"]=repr(e)
    print("SOURCE_OR_TEST_FAILURE",repr(e),flush=True)
res["limits"]=["Current official archive, no first-release vintage certification. 5-session lag not proof of no revisions. 2021-12-06 curve methodology change.","Annual cash, gold and Treasury proxies, no costs, year-end MDD only. Monthly same historical execution assumptions as SLX34.","All seen history. No promotion or threshold search."]
(out/"summary.json").write_text(json.dumps(res,indent=2,allow_nan=False)+"\n")
print("SLX46",json.dumps(res),flush=True)
