"""SLX03C: gold-cycle falsification and interest-bearing cash benchmark.
Fixed prior to execution: 2006-25, truncations through 2019/2023/2024,
2006-11, 2012-18, 2019-23, 2024-25; all rolling 3/5-year windows.
Equal monthly stock target refresh across primary arms. Original annual
cadence cash comparator also shown. Gold only if prior month-end above
MA200, or trailing 252-session total return above cash return.
No ex-post year selection as trading rule; best-year deletion is attribution.
"""
import argparse,json,hashlib,io,time,urllib.request
from pathlib import Path
import duckdb,numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load,EXPECTED
from pqm_signal_lab_sl02 import digest
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_sl04b3b4 import metric,bootstrap,replay as old_replay
FRED="https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3&cosd=2004-01-01&coed=2025-12-31"
def cash_series(dates,out):
    # Use an input snapshot when available; otherwise download official daily series.
    path=out/"DTB3.csv";err=[]
    for attempt in range(3):
        try:
            req=urllib.request.Request(FRED,headers={"User-Agent":"Mozilla/5.0"})
            raw=urllib.request.urlopen(req,timeout=20).read()
            q=pd.read_csv(io.BytesIO(raw),na_values=["."])
            assert "DTB3" in q and len(q)>5000
            break
        except Exception as e:
            err.append(str(e));time.sleep(1)
    else:
        return None,dict(status="BLOCKED_FRED",errors=err)
    path.write_bytes(raw)
    q.iloc[:,0]=pd.to_datetime(q.iloc[:,0]);s=pd.Series(pd.to_numeric(q.DTB3,errors="coerce").to_numpy(),index=pd.DatetimeIndex(q.iloc[:,0])).dropna()
    assert s.index.is_unique and s.index.is_monotonic_increasing and s.min()>=0 and s.max()<20
    # At least two calendar days publication lag, prior session's available quote.
    lag=(dates-pd.Timedelta(days=2))
    r=s.reindex(lag,method="ffill").to_numpy()/100
    y=r*365/360/(1-r*91/360) # approximate bond-equivalent yield, not realized bill index
    day=np.r_[0,np.diff(dates.values).astype("timedelta64[D]").astype(int)]
    net=np.maximum(0,y-.002)
    accrual=np.expm1(np.log1p(net)*day/365)
    return accrual,dict(status="OK",source=FRED,sha256=hashlib.sha256(raw).hexdigest(),observations=len(s),first=str(s.index[0]),last=str(s.index[-1]),expense_assumption=.002,lag_calendar_days=2,proxy="lagged approximate 91-day bill yield less 20bp; accrued by calendar days, not FDRXX or realized bill total return")
def replay(p,w,force,bp,recovery,cash):
    n,c=p.shape
    ret=pd.DataFrame(p).ffill().pct_change(fill_method=None).fillna(0).to_numpy()
    acct=np.zeros(c+1);acct[-1]=10000.;old=np.zeros(c)
    nav=[];turn=[];fees=[];cashweights=[];events=0;rejects=0;cashpnl=0.;pnl=0.
    for i in range(n):
        bad=~np.isfinite(p[i])
        if i:
            interest=float(acct[-1]*cash[i]);acct[-1]+=interest;cashpnl+=interest;pnl+=interest
            miss=bad&(acct[:c]>1e-8);loss=float(acct[:c][miss].sum())
            events+=int(miss.sum());acct[:c][miss]=0.;acct[-1]+=loss*recovery;pnl-=loss*(1-recovery)
            gain=acct[:c]*ret[i];acct[:c]+=gain;pnl+=float(gain.sum())
        total=float(acct.sum());fee=tr=0.
        if force[i] or np.max(np.abs(w[i]-old))>1e-11:
            old=w[i].copy();t=old.copy();rejects+=int((bad&(t>0)).sum());t[bad]=0.
            t=np.r_[t,1-t.sum()];after=total
            for _ in range(60):
                tr=float(np.abs((t*after-acct)[:-1]).sum());a=total-bp/10000*tr
                if abs(a-after)<1e-10:after=a;break
                after=a
            tr=float(np.abs((t*after-acct)[:-1]).sum());fee=total-after;acct=t*after
            assert abs(fee-bp/10000*tr)<1e-6
        assert acct.min()>=-1e-7 and acct.sum()>0
        nav.append(float(acct.sum()));turn.append(tr/total);fees.append(fee);cashweights.append(float(acct[-1]/acct.sum()))
    assert abs(10000+pnl-sum(fees)-nav[-1])<1e-4
    return np.array(nav),dict(turnover=float(sum(turn)),fee_usd=float(sum(fees)),cash_interest_usd=cashpnl,mean_cash=float(np.mean(cashweights)),missing_events=events,rejected=rejects)
def tests():
    p=np.array([[10.],[11.],[12.]])
    w=np.array([[0.],[.5],[.5]])
    f=np.zeros(3,bool)
    n,_=replay(p,w,f,10,1,np.zeros(3))
    v,_=old_replay(p,w,f,10,1)
    np.testing.assert_allclose(n,v)
    n,_=replay(p,np.zeros_like(w),f,10,1,np.array([0,.01,.02]))
    np.testing.assert_allclose(n,[10000,10100,10302])
    print("PASS cash accrual, zero-interest parity")
def trend_flags(p,dates,start,cash=None):
    d=dates[start:];months=d.to_period("M");last=np.r_[months[1:]!=months[:-1],True]
    ma=np.zeros(len(d),bool);mom=ma.copy();both=ma.copy()
    ma_state=mom_state=False
    for i in range(len(d)-1):
        if i==0 or last[i]:
            j=start+i
            ma_state=p[j]>p[j-199:j+1].mean()
            if cash is not None:
                mom_state=p[j]/p[j-252]>np.prod(1+cash[j-251:j+1])
            else:mom_state=p[j]/p[j-252]>1
        ma[i+1]=ma_state;mom[i+1]=mom_state;both[i+1]=ma_state and mom_state
    return ma,mom,both,np.r_[False,last[:-1]]
def main():
    a=argparse.ArgumentParser()
    for k in ("root","bridge","targets","out"):a.add_argument("--"+k)
    a.add_argument("--selftest",action="store_true");a=a.parse_args();tests()
    if a.selftest:return
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    dates,names,px,spy,m,hashes=load(a.root);f,meta=load_bridge(a.bridge);t,tm=decode_targets(a.targets,a.bridge)
    ds=dates[dates>=pd.Timestamp("1999-12-31")]
    assert len(ds)==6540 and np.array_equal(ds.to_numpy(dtype="datetime64[ns]"),f.index.to_numpy(dtype="datetime64[ns]"))
    root=Path(a.root)
    with duckdb.connect(":memory:") as c:
        c.read_parquet(str(root/"data/prices.parquet")).create_view("p")
        q=c.execute("""SELECT date,ticker,adj_close FROM p WHERE ticker IN ('GLD','IEF','SHY') AND date<=DATE '2025-12-31' AND isfinite(adj_close) AND adj_close>0 AND coalesce(source,'')<>'carried-patch' ORDER BY date,ticker""").df()
    assert not q.duplicated(["date","ticker"]).any()
    q.date=pd.to_datetime(q.date)
    z=q.pivot(index="date",columns="ticker",values="adj_close").reindex(index=dates,columns=["GLD","IEF","SHY"]).to_numpy()
    start=dates.get_loc(pd.Timestamp("2005-12-30"));d=dates[start:]
    assert np.isfinite(z[start-252:]).all()
    cr,cm=cash_series(dates,out)
    cash_ok=cr is not None and np.isfinite(cr[start-252:]).all()
    if not cash_ok:cr=np.zeros(len(dates))
    print("CASH_SOURCE",json.dumps(cm),flush=True)
    ix={k:i for i,k in enumerate(names)};cols=sorted(set(ix[k] for k in t.ticker));ii={names[j]:i for i,j in enumerate(cols)}
    champ=np.zeros((len(ds),len(cols)))
    for r in t.itertuples(index=False):champ[ds.get_loc(pd.Timestamp(r.date))+1,ii[r.ticker]]=r.w
    np.testing.assert_allclose(champ[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],atol=1e-12,rtol=0)
    cw=champ[ds.get_loc(d[0]):].copy();cw[0]=0
    left=1-cw.sum(axis=1);left[0]=0
    ma,mom,both,monthly=trend_flags(z[:,0],dates,start,cr if cash_ok else None)
    altered=z[:,0].copy();cut=start+504;altered[cut+1:]*=1.5
    for a1,b1 in zip(trend_flags(z[:,0],dates,start,cr),trend_flags(altered,dates,start,cr)):
        np.testing.assert_array_equal(a1[:cut-start+2],b1[:cut-start+2])
    annual=monthly & np.r_[False,d.month[:-1]==12]
    zz=np.zeros((len(d),3));panel=np.column_stack((px[start:,cols],z[start:]))
    def vec(gold=0,bond=0,short=0):
        return np.column_stack((left*gold,left*bond,left*short))
    configs={"zero_annual":(zz,annual,False),"zero_monthly":(zz,monthly,False),
      "cash_annual":(zz,annual,True),"cash":(zz,monthly,True),
      "shy":(vec(short=1),monthly,True),"ief":(vec(bond=1),monthly,True),
      "gold":(vec(gold=1),monthly,True),"gold_bond":(vec(gold=.5,bond=.5),monthly,True),
      "gold25":(vec(gold=.25),monthly,True),"gold50":(vec(gold=.5),monthly,True),
      "gold_ma200":(vec(gold=ma.astype(float)),monthly,True),
      "gold_excess12":(vec(gold=mom.astype(float)),monthly,True),
      "gold_both":(vec(gold=both.astype(float)),monthly,True)}
    if not cash_ok:configs={k:v for k,v in configs.items() if k not in ("cash","cash_annual","gold_excess12","gold_both")}
    periods={"full":("2006","2025"),"through2019":("2006","2019"),"through2023":("2006","2023"),"through2024":("2006","2024"),
      "2006_11":("2006","2011"),"2012_18":("2012","2018"),"2019_23":("2019","2023"),"2024_25":("2024","2025")}
    def span(lo,hi):return max(0,d.searchsorted(pd.Timestamp(lo+"-01-01"))-1),d.searchsorted(pd.Timestamp(hi+"-12-31"),side="right")
    result=dict(status="EXPLORATORY_GOLD_CYCLE",cash_source=cm,hashes=hashes,fixture_sha=meta["summary"]["fixture_sha256"],metrics=[],annual=[],pairs=[],rolling=[],regimes=[],limits=["Same monthly rebalance across primary arms; annual control distinct. Whole-book trades, not independent stock sleeve.",
      "Gold filters use last observed month-end; trade next session close. All history seen. Annual deletions diagnostic only.",
      "Cash yield is an approximate lagged rate minus fixed 20bp, not FDRXX historical NAV.",
      "Hypothetical first-missing stock liquidation; ETF source not independently verified."])
    curves={}
    for k,(v,force,earn) in configs.items():
        w=np.column_stack((cw,v));active=w.any(axis=0)
        assert np.all(w>=-1e-10) and np.max(w.sum(axis=1))<=1+1e-10
        for tag,bp,rec in (("primary",10,1.),("cost30",30,1.),("recovery0",10,0.)):
            nav,st=replay(panel[:,active],w[:,active],force&(w.sum(axis=1)>0),bp,rec,cr[start:] if earn else np.zeros(len(d)))
            curves[k,tag]=nav;mp={}
            for lab,(lo,hi) in periods.items():
                l,r=span(lo,hi);mp[lab]=metric(nav[l:r],spy[start+l:start+r],d[l:r])
            result["metrics"].append(dict(model=k,scenario=tag,periods=mp,mean_gold_target=float(v[:,0].mean()),**st))
        print("SLX03C_MODEL",k,flush=True)
    # Calendar year endpoint attribution; all annual log contributions add to total.
    base="cash" if cash_ok else "shy"
    standalone=z[start:,0]/z[start,0];cashnav=np.cumprod(1+cr[start:]);cashnav/=cashnav[0]
    for k in configs:
        n=curves[k,"primary"];b=curves[base,"primary"]
        diff=pd.Series(np.log(n/b),index=d).diff().dropna()
        by=diff.groupby(diff.index.year).sum()
        for year,ex in by.items():
            l,r=span(str(year),str(year))
            result["annual"].append(dict(model=k,year=int(year),return_=float(n[r-1]/n[l]-1),base_return=float(b[r-1]/b[l]-1),gold_return=float(standalone[r-1]/standalone[l]-1),cash_return=float(cashnav[r-1]/cashnav[l]-1),log_excess=float(ex)))
        if k==base:continue
        total=float(by.sum())
        best=by.sort_values(ascending=False)
        result["pairs"].append(dict(model=k,base=base,positive_years=int((by>0).sum()),years=len(by),
            total_log_excess=total,annual_log=float(diff.mean()*252),recent24_25_log=float(by.loc[2024:2025].sum()),
            annual_log_excluding_best1=float((total-best.iloc[0])/(len(by)-1)),annual_log_excluding_best2=float((total-best.iloc[:2].sum())/(len(by)-2)),
            top_years=[int(y) for y in best.index[:2]],bootstrap=bootstrap(pd.Series(np.log(n/b),index=d).resample("ME").last().diff().dropna())))
        for h in (3,5):
            vals=[]
            for year in range(2006,2026-h+1):
                l,r=span(str(year),str(year+h-1))
                vals.append(dict(start=year,end=year+h-1,annual_log=float(np.log((n[r-1]/n[l])/(b[r-1]/b[l]))/h)))
            result["rolling"].append(dict(model=k,h=h,positive=sum(x["annual_log"]>0 for x in vals),n=len(vals),worst=min(vals,key=lambda x:x["annual_log"]),windows=vals))
    # Forward 1-month return conditional on known signal, no overlapping months.
    month=pd.Series(np.arange(len(d)),index=d).resample("ME").last().to_numpy()
    for lab,flag in (("ma200",ma),("excess12",mom),("both",both)):
        for state in (True,False):
            vals=[]
            for i,j in zip(month[:-1],month[1:]):
                if flag[i+1]==state:vals.append(float(np.log((standalone[j]/standalone[i+1])/(cashnav[j]/cashnav[i+1]))))
            result["regimes"].append(dict(signal=lab,state=state,n=len(vals),mean_log=float(np.mean(vals)) if vals else None,positive=int(sum(x>0 for x in vals))))
    result["base"]=base
    pd.DataFrame({"__".join(k):v for k,v in curves.items()},index=d).to_csv(out/"slx03c_nav.csv.gz",compression="gzip")
    (out/"slx03c.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX03C_RESULT "+json.dumps(result,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
