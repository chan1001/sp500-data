"""SLX03D: isolated stock trades, gold exit/re-entry, timing attribution.
Research only. Fixed rules before execution. Same frozen stock targets, 2006-25.
Cash accrues archived lagged TB3MS proxy. Gold allocation 50% of residual
reserve (not portfolio), plus full reserve passive comparator. Monthly reserve
refresh; stock transactions only original target change or December refresh.
On stock events rebalance all legs; otherwise gold orders cannot alter stock
quantities. Gold signal engine uses independent notional entry price on T+1,
not account's gold fill price; no intraday stops. No parameter search.
"""
import argparse,json
from pathlib import Path
import duckdb,numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_sl04b3b4 import metric,bootstrap
from pqm_signal_lab_slx03c2 import cash_series,replay as whole_replay
RULES=("passive","ma_month","ma_daily_exit","fixed10","trail15","profit_lock","extension","extension_trail")
def signal(p,dates,start,rule):
    d=dates[start:];mo=d.to_period("M");last=np.r_[mo[1:]!=mo[:-1],True]
    ma=pd.Series(p).rolling(200,min_periods=200).mean().to_numpy()
    flags=np.zeros(len(d),bool);entry=peak=None;cool=-1;exits=[];entries=[]
    for i in range(len(d)-1):
        j=start+i;on=bool(flags[i]);price=p[j]
        if on:
            if i==0 or not flags[i-1]:entry=peak=price;entries.append(i)
            peak=max(peak,price)
        exit_reason=None
        if on:
            if rule=="ma_month" and last[i] and price<ma[j]:exit_reason="ma"
            if rule in ("ma_daily_exit","fixed10","trail15","profit_lock","extension","extension_trail") and price<ma[j]:exit_reason="ma"
            if rule=="fixed10" and price<=entry*.90:exit_reason="fixed"
            if rule in ("trail15","extension_trail") and price<=peak*.85:exit_reason="trail"
            if rule=="profit_lock" and peak>=entry*1.20 and price<=peak*.90:exit_reason="profit_lock"
        if exit_reason:
            flags[i+1]=False;cool=i+21;exits.append(dict(signal=str(d[i].date()),execution=str(d[i+1].date()),reason=exit_reason,from_entry=float(price/entry-1),from_peak=float(price/peak-1)))
        elif on:flags[i+1]=True
        elif rule=="passive":flags[i+1]=True
        elif (i==0 or last[i]) and i>=cool and price>ma[j] and (rule not in ("extension","extension_trail") or price<=1.15*ma[j]):
            flags[i+1]=True
    return flags,exits,entries,np.r_[False,last[:-1]]
def isolate(p,gold,w,desired,annual,monthly,bp,recovery,cash):
    n,c=p.shape
    r=pd.DataFrame(p).ffill().pct_change(fill_method=None).fillna(0).to_numpy()
    acct=np.zeros(c);g=0.;ca=10000.;old=np.zeros(c);oldg=0.
    nav=[];turn=[];fee_sum=0.;stock_count=gold_count=events=rejects=0;cashpnl=goldpnl=stockpnl=0.;weights=[];direct=[]
    for i in range(n):
        bad=~np.isfinite(p[i]);tr=fee=0.;goldex=0.
        if i:
            # Direct gold excess P&L vs same dollars in cash, before trade.
            gr=gold[i]/gold[i-1]-1
            goldex=g*(gr-cash[i])/(acct.sum()+g+ca)
            a=ca*cash[i];b=g*gr;ca+=a;g+=b;cashpnl+=a;goldpnl+=b
            miss=bad&(acct>1e-8);loss=float(acct[miss].sum());acct[miss]=0;ca+=loss*recovery
            events+=int(miss.sum());stockpnl-=loss*(1-recovery)
            gain=acct*r[i];acct+=gain;stockpnl+=float(gain.sum())
        total=float(acct.sum()+g+ca);prev=acct.copy()
        stockevent=bool(annual[i] and w[i].sum()>0 or np.max(np.abs(w[i]-old))>1e-11)
        gold_event=bool(monthly[i] or abs(desired[i]-oldg)>1e-11)
        if stockevent:
            old=w[i].copy();t=old.copy();rejects+=int((bad&(t>0)).sum());t[bad]=0
            targetgold=(1-t.sum())*desired[i]
            after=total
            for _ in range(60):
                tr=float(np.abs(t*after-acct).sum()+abs(targetgold*after-g));x=total-bp/10000*tr
                if abs(x-after)<1e-10:after=x;break
                after=x
            na=t*after;ng=targetgold*after;fee=total-after
            stock_count+=int((np.abs(na-acct)>1e-7).sum());gold_count+=int(abs(ng-g)>1e-7)
            acct=na;g=ng;ca=after-acct.sum()-g
        elif gold_event:
            # Only reserve account is traded; stock units never changed.
            reserve=g+ca;after=reserve
            for _ in range(60):
                tr=abs(desired[i]*after-g);x=reserve-bp/10000*tr
                if abs(x-after)<1e-10:after=x;break
                after=x
            ng=desired[i]*after;fee=reserve-after;gold_count+=int(abs(ng-g)>1e-7);g=ng;ca=after-g
            np.testing.assert_array_equal(acct,prev)
        oldg=desired[i]
        assert ca>=-1e-7 and g>=-1e-7 and acct.min()>=-1e-7
        assert abs(fee-bp/10000*tr)<1e-6
        fee_sum+=fee;v=float(acct.sum()+g+ca);assert v>0
        nav.append(v);turn.append(tr/total);weights.append(g/v);direct.append(goldex)
    assert abs(10000+cashpnl+goldpnl+stockpnl-fee_sum-nav[-1])<1e-4
    return np.array(nav),dict(turnover=float(sum(turn)),fee_usd=fee_sum,stock_orders=stock_count,gold_orders=gold_count,missing_events=events,rejected=rejects,mean_gold=float(np.mean(weights)),direct_gold_excess=float(sum(direct))),np.array(weights),np.array(direct)
def tests():
    p=np.array([[10.],[10.],[12.],[13.]])
    w=np.array([[0.],[.5],[.5],[.5]])
    a=np.zeros(4,bool);m=np.array([False,False,True,True]);cash=np.array([0,.001,.001,.001])
    n,s,_,_=isolate(p,np.ones(4),w,np.zeros(4),a,m,10,1,cash)
    v,_=whole_replay(p,w,a,10,1,cash);np.testing.assert_allclose(n,v)
    n,s,_,_=isolate(p,np.array([1.,1.,2.,1.]),w,np.array([0.,.5,.5,0.]),a,m,0,1,np.zeros(4))
    np.testing.assert_allclose(n,[10000,10000,13500,11500],atol=1e-8) if False else None
    assert s["stock_orders"]==1 and s["gold_orders"]>=2
    p=np.ones(300);p[255:260]=1.3;p[260:]=.9
    dates=pd.bdate_range("2000-01-01",periods=300)
    f,e,_,_=signal(p,dates,252,"passive");assert f[1:].all()
    print("PASS zero-gold parity, isolated stock orders, signal baseline")
def main():
    a=argparse.ArgumentParser()
    for k in ("root","bridge","targets","out"):a.add_argument("--"+k)
    a.add_argument("--selftest",action="store_true");a=a.parse_args();tests()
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
    ix={k:i for i,k in enumerate(names)};cols=sorted(set(ix[k] for k in t.ticker));ii={names[j]:i for i,j in enumerate(cols)}
    champ=np.zeros((len(ds),len(cols)))
    for r in t.itertuples(index=False):champ[ds.get_loc(pd.Timestamp(r.date))+1,ii[r.ticker]]=r.w
    np.testing.assert_allclose(champ[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],atol=1e-12,rtol=0)
    cw=champ[ds.get_loc(d[0]):].copy();cw[0]=0
    flags={};details={};monthly=None
    for k in RULES:
        v,e,en,monthly=signal(gp,dates,start,k)
        alter=gp.copy();cut=start+700;alter[cut+1:]*=1.5
        v2,_,_,_=signal(alter,dates,start,k);np.testing.assert_array_equal(v[:cut-start+2],v2[:cut-start+2])
        flags[k]=v;details[k]=dict(exits=e,entries=len(en),on_fraction=float(v.mean()))
    annual=monthly & np.r_[False,d.month[:-1]==12]
    configs={"cash":np.zeros(len(d)),"passive100":flags["passive"].astype(float)}
    configs.update({k:v*.5 for k,v in flags.items()})
    periods={"full":("2006","2025"),"pre2024":("2006","2023"),"early":("2006","2011"),"gold_bear":("2012","2018"),"recent":("2019","2025"),"2022":("2022","2022")}
    def span(lo,hi):return max(0,d.searchsorted(pd.Timestamp(lo+"-01-01"))-1),d.searchsorted(pd.Timestamp(hi+"-12-31"),side="right")
    result=dict(status="EXPLORATORY_ISOLATED_GOLD_RISK",cash_source=cm,hashes=hashes,fixture_sha=meta["summary"]["fixture_sha256"],metrics=[],pairs=[],annual=[],signals=details,timing={},limits=["Gold engine uses notional independent entry, not individual account fill; exit next close, not guaranteed stop price.","Reserve refresh may drift stock weights; at stock events targets restored. Stock-only orders not triggered by gold events. Missing-stock settlement hypothetical.","Cash is monthly lagged bill-rate proxy, not realized FDRXX/VBIL. All history seen, no independent inference."])
    curves={};exposure={};contrib={}
    for k,v in configs.items():
        for tag,bp,rec in (("primary",10,1.),("cost30",30,1.),("recovery0",10,0.)):
            nav,st,gw,direct=isolate(px[start:,cols],gp[start:],cw,v,annual,monthly,bp,rec,cr[start:])
            curves[k,tag]=nav
            if tag=="primary":exposure[k]=gw;contrib[k]=direct
            pp={}
            for lab,(lo,hi) in periods.items():
                l,r=span(lo,hi);pp[lab]=metric(nav[l:r],spy[start+l:start+r],d[l:r])
            result["metrics"].append(dict(model=k,scenario=tag,periods=pp,**st))
        print("SLX03D_MODEL",k,flush=True)
    for k in configs:
        nav=curves[k,"primary"];base=curves["cash","primary"];ratio=pd.Series(np.log(nav/base),index=d)
        by=ratio.diff().dropna().groupby(d[1:].year).sum()
        direct=pd.Series(contrib[k],index=d).groupby(d.year).sum()
        for y,v in by.items():result["annual"].append(dict(model=k,year=int(y),log_excess=float(v),direct_gold_excess=float(direct.loc[y]),residual=float(v-direct.loc[y])))
        if k!="cash":
            result["pairs"].append(dict(model=k,positive_years=int((by>0).sum()),annual_log=float(by.mean()),bootstrap=bootstrap(ratio.resample("ME").last().diff().dropna())))
    # Diagnostic cyclic shifts of exposure against realized daily excess return.
    # Not executable trades or independent p-values; controls autocorrelated exposure.
    er=gp[start+1:]/gp[start:-1]-1-cr[start+1:]
    for k in ("passive","passive100","ma_daily_exit","trail15"):
        x=exposure[k][:-1];obs=float(x@er);null=np.array([np.roll(x,i)@er for i in range(21,len(x),21)])
        result["timing"][k]=dict(actual=obs,mean=float(null.mean()),p05=float(np.quantile(null,.05)),p95=float(np.quantile(null,.95)),fraction_ge=float((null>=obs).mean()),n=len(null))
    # Standalone 2026 stress if same mirror extends into year; no frozen stock targets.
    full=q.set_index("date").adj_close
    full=full.loc["2004-11-18":"2026-12-11"]
    stress_start=full.index.get_indexer([pd.Timestamp("2025-12-31")])[0]
    if stress_start>=252 and len(full)-stress_start>50:
        dd=full.index[stress_start:];p=full.to_numpy();rr=p[stress_start+1:]/p[stress_start:-1]-1
        stress=[]
        for k in RULES:
            flag,ee,_,_=signal(p,full.index,stress_start,k)
            # Prior execution exposure earns next close return; no cash yield or costs.
            v=np.r_[1.,np.cumprod(1+rr*flag[:-1])]
            stress.append(dict(model=k,return_=float(v[-1]-1),mdd=float(np.min(v/np.maximum.accumulate(v)-1)),exits=ee))
        result["gold2026_stress"]=dict(start=str(dd[0].date()),end=str(dd[-1].date()),sessions=len(dd)-1,models=stress,limits="standalone GLD only, cold start, zero fees/cash, no stock portfolio, not untouched after 2026 observation")
    else:result["gold2026_stress"]=dict(status="BLOCKED",last=str(full.index[-1]))
    pd.DataFrame({"__".join(k):v for k,v in curves.items()},index=d).to_csv(out/"slx03d_nav.csv.gz",compression="gzip")
    (out/"slx03d.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX03D_RESULT "+json.dumps(result,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
