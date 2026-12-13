"""SLX34 fixed risk-price diagnostics, no production changes."""
import sys,json,hashlib,urllib.request,io,math,datetime
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_slx03c2 import cash_series,replay,tests
from breadth import build
out=Path("lab34/results");out.mkdir(parents=True,exist_ok=True)
rawdir=out/"raw";rawdir.mkdir(exist_ok=True)
sources={};series={}
for key,url in {
    "VIX":"https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv",
    "VIX3M":"https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX3M_History.csv",
    "HY":"https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2"
}.items():
    rec={"url":url,"utc":datetime.datetime.now(datetime.timezone.utc).isoformat()};sources[key]=rec
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"PQM public research data"}),timeout=30) as f:b=f.read(20_000_001)
        assert 0<len(b)<=20_000_000
        (rawdir/(key+".csv")).write_bytes(b);rec["sha256"]=hashlib.sha256(b).hexdigest()
        t=pd.read_csv(io.BytesIO(b));t.columns=[c.strip().upper() for c in t.columns]
        dc="DATE" if "DATE" in t else "OBSERVATION_DATE";vc="BAMLH0A0HYM2" if key=="HY" else "CLOSE" if "CLOSE" in t else key
        s=pd.Series(pd.to_numeric(t[vc],errors="coerce").to_numpy(),index=pd.to_datetime(t[dc],format="mixed")).dropna().sort_index()
        assert s.index.is_unique and (s>0).all()
        s=s.loc[:"2025-12-31"];assert len(s)>1000
        series[key]=s;rec.update(status="ok",n=len(s),first=str(s.index[0].date()),last=str(s.index[-1].date()),columns=list(t.columns))
    except Exception as e:rec.update(status="failed",error=repr(e))
    print("SOURCE",key,rec,flush=True)
tests()
dates,names,px,spy,m,hashes=load(sys.argv[1]);start=dates.get_loc(pd.Timestamp("2009-12-31"));d=dates[start:]
cash,_=cash_series(dates,out);cash=cash[start:];assert np.isfinite(cash).all()
# Reuse prior breadth/MA200 formation definitions, target T+1.
breadth,monthly,br=build(dates,px,spy,m,start)
del px
p=pd.Series(spy,index=dates);rv=p.pct_change(fill_method=None).pow(2).rolling(21).mean()*252
sigdates=d[np.r_[monthly[1:],True]]
sigdates=sigdates[sigdates<d[-1]]
assert len(sigdates)==192
q=pd.DataFrame(index=sigdates);q["ma200"]=p.reindex(sigdates)>p.rolling(200).mean().reindex(sigdates)
q["rv"]=rv.reindex(sigdates);q["rv20"]=q.rv>.04
for key in ("VIX","VIX3M"):
    if key in series:q[key]=series[key].reindex(sigdates)
if "VIX" in q:q["vrp"]=q.VIX.pow(2)/10000-q.rv
if "VIX" in q and "VIX3M" in q:q["curve"]=q.VIX-q.VIX3M
if "HY" in series:
    s=series["HY"]
    def lagval(j):
        t=dates[j-5];z=s.loc[:t]
        if len(z)==0 or (t-z.index[-1]).days>10:return np.nan
        return float(z.iloc[-1])
    q["hy"]= [lagval(dates.get_loc(t)) for t in q.index]
    q["hy_change"]= [lagval(dates.get_loc(t))-lagval(dates.get_loc(t)-63) for t in q.index]
features={"rv20":("rv",lambda s:s>.04),"vrp_negative":("vrp",lambda s:s<0),"vix_inversion":("curve",lambda s:s>0),"hy_widen":("hy_change",lambda s:s>=1)}
flags={};coverage={}
for k,(c,fn) in features.items():
    n=int(q[c].notna().sum()) if c in q else 0
    coverage[k]={"n":n,"total":len(q),"admitted":n==len(q)}
    if n==len(q):
        flags[k]=fn(q[c]);q[k]=flags[k]
        coverage[k]["flag_months"]=int(flags[k].sum())
q.to_csv(out/"formations.csv",index_label="date")
# Same monthly rebalance schedule for all arms, following session close, actual drift between.
targets={"SPY":np.r_[0.,np.ones(len(d)-1)],"MA200":breadth["spy200"].copy(),"breadth_vote":breadth["breadth_vote"].copy()}
for k,f in flags.items():
    z=np.zeros(len(d))
    for t,v in f.items():
        j=d.get_loc(t)+1;z[j:]=.5 if v else 1.
    targets[k]=z
    targets["MA200+"+k]=z*targets["MA200"]
for k in list(targets):
    targets[k][0]=0
for k in list(targets):
    if k!="SPY":targets["const_"+k]=np.r_[0.,np.full(len(d)-1,targets[k][1:].mean())]
def metric(nav):
    r=nav[1:]/nav[:-1]-1
    return dict(cagr=float((nav[-1]/nav[0])**(252/len(r))-1),mdd=float(np.min(nav/np.maximum.accumulate(nav)-1)),vol=float(r.std(ddof=1)*np.sqrt(252)),sharpe_zero=float(r.mean()/r.std(ddof=1)*np.sqrt(252)))
periods={"full":(2010,2025),"early":(2010,2016),"late":(2017,2025),"pre2024":(2010,2023)}
def segment(nav,lo,hi):
    l=d.searchsorted(pd.Timestamp(f"{lo}-01-01"))-1;r=d.searchsorted(pd.Timestamp(f"{hi}-12-31"),side="right")
    return nav[max(0,l):r]
curves={};metrics=[];pairs=[]
for bp in (10,30):
    for k,z in targets.items():
        nav,st=replay(spy[start:,None],z[:,None],monthly,bp,1.,cash)
        curves[k,bp]=nav
        metrics.append(dict(arm=k,bp=bp,mean_target=float(z[1:].mean()),**st,periods={a:metric(segment(nav,*b)) for a,b in periods.items()}))
    for k in targets:
        if k=="SPY" or k.startswith("const_"):continue
        bases=["MA200" if k.startswith("MA200+") else "SPY","const_"+k]
        for base in bases:
            x=np.diff(np.log(curves[k,bp]/curves[base,bp]))
            y=pd.Series(x,index=d[1:]).groupby(d[1:].year).sum()
            pairs.append(dict(arm=k,base=base,bp=bp,mean=float(y.mean()),wins=int((y>1e-12).sum()),drop_best2=float(y.sort_values().iloc[:-2].mean()),annual={str(i):float(v) for i,v in y.items()}))
# Fixed nonoverlap, select every month or every quarter, skip overlapping or incomplete endpoints.
pred={}
for h in (21,63):
    events=[];prev_exit=-1
    for t,row in q.iterrows():
        if h==63 and t.month not in (3,6,9,12):continue
        j=d.get_loc(t)+1;end=j+h
        if j<prev_exit or end>=len(d):continue
        prev_exit=end
        ret=spy[start+end]/spy[start+j]-1;rf=np.prod(1+cash[j+1:end+1])-1
        events.append(dict(date=str(t.date()),excess=float(ret-rf),ma200=bool(row.ma200),**{k:bool(row[k]) for k in flags},**({"vrp":float(row.vrp)} if "vrp" in row and np.isfinite(row.vrp) else {})))
    a=pd.DataFrame(events);stats={}
    for k in flags:
        cells={}
        for st,mask in (("all",np.ones(len(a),bool)),("above_ma",a.ma200),("below_ma",~a.ma200)):
            for v in (False,True):
                x=a.loc[mask&(a[k]==v),"excess"]
                cells[st+("_flag" if v else "_clear")]=dict(n=len(x),mean=float(x.mean()) if len(x) else None,median=float(x.median()) if len(x) else None)
        stats[k]=cells
    corr=float(a.vrp.corr(a.excess)) if "vrp" in a and a.vrp.notna().sum()>3 else None
    pred[str(h)]=dict(n=len(a),cells=stats,vrp_corr=corr,events=events)
pd.DataFrame({f"{k}__{bp}":v for (k,bp),v in curves.items()},index=d).to_csv(out/"nav.csv.gz",compression={"method":"gzip","mtime":0})
result=dict(mode="seen_history_only",sources=sources,coverage=coverage,price_hashes=hashes,metrics=metrics,pairs=pairs,predictors=pred,limits=["Current vintage FRED; publication lag not independent PIT evidence.","VIX minus trailing squared returns is a proxy, not paper's expected variance risk premium.","Historical index series may contain backfilled values.","Monthly T+1 close, all arms rebalance monthly, constant exposure is ex-post diagnostic. No R35 overlay; no future OOS.","Predictor cells descriptive and may be small. No multiplicity-adjusted significance."])
(out/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
print("SLX34_RESULT",json.dumps(dict(coverage=coverage,metrics=[dict(arm=r["arm"],bp=r["bp"],full=r["periods"]["full"],early=r["periods"]["early"],late=r["periods"]["late"]) for r in metrics],pairs=[{k:v for k,v in r.items() if k!="annual"} for r in pairs],predictors={k:{x:y for x,y in v.items() if x!="events"} for k,v in pred.items()})),flush=True)
