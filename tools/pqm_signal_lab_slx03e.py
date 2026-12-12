"""SLX03E: strategic gold core vs tactical reserve, absolute cap and signal ensemble.
Fixed hypotheses; 2006-25 seen sample; 2026 separate observed stress only.
Capital floor budget reduces stock target proportionally, matched cash controls.
Gold core target is refreshed at stock events/month-end, not guaranteed daily
floor; gold cap is a target at trade, optional next-close trim after breach.
Gold-only trades cannot alter stocks. No leverage. No production changes.
"""
import argparse,json
from pathlib import Path
import duckdb,numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_sl04b3b4 import metric,bootstrap
from pqm_signal_lab_slx03c2 import cash_series,replay as whole_replay

from pqm_signal_lab_slx03d import isolate,signal
def allocate(p,gold,w,desired,annual,monthly,bp,recovery,cash,floor=0.,cap=1.,guard=False):
    n,c=p.shape
    r=pd.DataFrame(p).ffill().pct_change(fill_method=None).fillna(0).to_numpy()
    acct=np.zeros(c);g=0.;ca=10000.;old=np.zeros(c);oldg=0.
    nav=[];turn=[];breaches=0;guard_trades=0;fee_sum=0.;stock_count=gold_count=events=rejects=0;cashpnl=goldpnl=stockpnl=0.;weights=[];direct=[]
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
        gold_event=bool(i==1 or monthly[i] or abs(desired[i]-oldg)>1e-11)
        trim=bool(guard and i and weights[-1]>cap+1e-10)
        def target(reserve,total_after):
            base=min(reserve,floor*total_after)
            return min(reserve,cap*total_after,base+desired[i]*max(0.,reserve-base))
        if stockevent:
            old=w[i].copy();t=old.copy();rejects+=int((bad&(t>0)).sum());t[bad]=0
            
            after=total
            for _ in range(60):
                tr=float(np.abs(t*after-acct).sum()+abs(target((1-t.sum())*after,after)-g));x=total-bp/10000*tr
                if abs(x-after)<1e-10:after=x;break
                after=x
            na=t*after;ng=target((1-t.sum())*after,after);fee=total-after
            stock_count+=int((np.abs(na-acct)>1e-7).sum());gold_count+=int(abs(ng-g)>1e-7)
            acct=na;g=ng;ca=after-acct.sum()-g
        elif gold_event or trim:
            # Only reserve account is traded; stock units never changed.
            reserve=g+ca;after=reserve
            for _ in range(60):
                ng=target(after,acct.sum()+after) if gold_event else min(g,cap*(acct.sum()+after));tr=abs(ng-g);x=reserve-bp/10000*tr
                if abs(x-after)<1e-10:after=x;break
                after=x
            ng=target(after,acct.sum()+after) if gold_event else min(g,cap*(acct.sum()+after));fee=reserve-after;
            guard_trades+=int(trim and not gold_event and abs(ng-g)>1e-7);gold_count+=int(abs(ng-g)>1e-7);g=ng;ca=after-g
            np.testing.assert_array_equal(acct,prev)
        oldg=desired[i]
        assert ca>=-1e-7 and g>=-1e-7 and acct.min()>=-1e-7
        assert abs(fee-bp/10000*tr)<1e-6
        fee_sum+=fee;v=float(acct.sum()+g+ca);assert v>0
        nav.append(v);turn.append(tr/total);weights.append(g/v);breaches+=int(g/v>cap+1e-8);direct.append(goldex)
    assert abs(10000+cashpnl+goldpnl+stockpnl-fee_sum-nav[-1])<1e-4
    return np.array(nav),dict(turnover=float(sum(turn)),fee_usd=fee_sum,stock_orders=stock_count,gold_orders=gold_count,missing_events=events,rejected=rejects,mean_gold=float(np.mean(weights)),max_gold=float(max(weights)),cap_breach_days=breaches,guard_trades=guard_trades,direct_gold_excess=float(sum(direct))),np.array(weights),np.array(direct)

def tests():
    p=np.array([[10.],[10.],[12.],[13.]])
    w=np.array([[0.],[.5],[.5],[.5]])
    a=np.zeros(4,bool);m=np.array([False,False,True,True]);c=np.zeros(4)
    g=np.array([1.,1.,2.,1.]);v=np.array([0.,.5,.5,0.])
    n,s,_,_=allocate(p,g,w,v,a,m,0,1,c)
    np.testing.assert_allclose(n,[10000,10000,13500,12125])
    x,_,_,_=isolate(p,g,w,v,a,m,0,1,c);np.testing.assert_allclose(x,n)
    assert s["stock_orders"]==1
    n,s,gw,_=allocate(p,g,w,v,a,m,10,1,c,cap=.1,guard=True)
    assert gw[1]<=.1+1e-10 and gw[2]<=.1+1e-10
    assert s["stock_orders"]==1
    n,s,gw,_=allocate(p,g,w,np.zeros(4),a,m,0,1,c,floor=.1,cap=.1)
    assert gw[1]==.1 and abs(gw[2]-.1)<1e-12
    print("PASS active numeric ledger, uncapped parity, stock isolation, cap")
def votes(p,dates,start,cash):
    d=dates[start:];mo=d.to_period("M");last=np.r_[mo[1:]!=mo[:-1],True]
    arr={k:np.zeros(len(d)) for k in ("ma","excess","mom6","drawdown","vote2","vote_fraction","all3","vote_dd","vol_budget")}
    state={}
    for i in range(len(d)-1):
        j=start+i
        if i==0 or last[i]:
            a=p[j]>p[j-199:j+1].mean()
            b=p[j]/p[j-252]>np.prod(1+cash[j-251:j+1])
            c=p[j]/p[j-126]>1
            dd=p[j]/p[j-251:j+1].max()>=.85
            score=int(a)+int(b)+int(c)
            vol=np.std(np.diff(np.log(p[j-63:j+1])),ddof=1)*np.sqrt(252)
            state=dict(ma=a,excess=b,mom6=c,drawdown=dd,vote2=score>=2,vote_fraction=score/3,all3=score==3,vote_dd=(score>=2 and dd),vol_budget=min(1,.15/max(vol,1e-10)))
        for k,v in state.items():arr[k][i+1]=v
    return arr,np.r_[False,last[:-1]]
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
    vs,monthly=votes(gp,dates,start,cr);annual=monthly & np.r_[False,d.month[:-1]==12]
    alter=gp.copy();cut=start+700;alter[cut+1:]*=1.5
    v2,_=votes(alter,dates,start,cr)
    for k in vs:np.testing.assert_array_equal(vs[k][:cut-start+2],v2[k][:cut-start+2])
    zero=np.zeros(len(d));one=np.r_[0.,np.ones(len(d)-1)]
    # Tuple: scale stock, strategic floor, reserve fraction array, absolute cap, next-close cap guard, pair control
    models={"cash":(1,0,zero,1,False,"cash"),
      "cash95":(.95,0,zero,1,False,"cash"),"cash90":(.90,0,zero,1,False,"cash"),
      "core5":(.95,.05,zero,.05,False,"cash95"),"core10":(.9,.1,zero,.1,False,"cash90"),
      "reserve50":(1,0,.5*one,1,False,"cash"),
      "reserve_cap10":(1,0,.5*one,.10,False,"cash"),
      "reserve_cap20":(1,0,.5*one,.20,False,"cash"),
      "reserve_guard20":(1,0,.5*one,.20,True,"reserve_cap20"),
      "core5_reserve":(.95,.05,.25*one,.20,False,"cash95"),
      "core10_reserve":(.9,.1,.25*one,.20,False,"cash90")}
    # Common 20% cap and same equity capital for all signal arms. No fitted weighting.
    for k in ("ma","excess","mom6","drawdown","vote2","vote_fraction","all3","vote_dd","vol_budget"):
        models["signal_"+k]=(1,0,.5*vs[k],.20,False,"reserve_cap20")
    models["core5_vote"]=(.95,.05,.25*vs["vote_fraction"],.20,False,"core5_reserve")
    # Exposure-matched fixed allocation diagnostic uses full-sample mean signal ON,
    # knowingly hindsight, not deployable or a fitted candidate.
    for k in ("ma","vote2","vote_fraction","all3"):
        models["matched_"+k]=(1,0,.5*float(vs[k][1:].mean())*one,.20,False,"cash")
    periods={"full":("2006","2025"),"pre2024":("2006","2023"),"early":("2006","2011"),"gold_bear":("2012","2018"),"recent":("2019","2025"),"2022":("2022","2022"),"through2019":("2006","2019")}
    def span(lo,hi):return max(0,d.searchsorted(pd.Timestamp(lo+"-01-01"))-1),d.searchsorted(pd.Timestamp(hi+"-12-31"),side="right")
    result=dict(status="EXPLORATORY_CORE_AND_SIGNAL_ENSEMBLE",cash_source=cm,hashes=hashes,fixture_sha=meta["summary"]["fixture_sha256"],metrics=[],pairs=[],rolling=[],signals={k:float(v[1:].mean()) for k,v in vs.items()},limits=["Gold core target is not guaranteed daily floor; absolute cap at trade, not a continuous ceiling. Guard reacts next close.","Core reduces stock capital; matched cash controls use same scale. Gold-only events do not rebalance stocks.","Matched signal controls use hindsight mean signal fraction, not exact mean realized exposure, not deployable.","All 2006-25 data seen; no multiple-test adjusted inference or independent validation.","Cash proxy, hypothetical missing-stock settlement, no independent ETF data check."])
    curves={}
    for k,(scale,floor,frac,cap,guard,control) in models.items():
        for tag,bp,rec in (("primary",10,1.),("cost30",30,1.),("recovery0",10,0.)):
            nav,st,gw,direct=allocate(px[start:,cols],gp[start:],cw*scale,frac,annual,monthly,bp,rec,cr[start:],floor,cap,guard)
            curves[k,tag]=nav;pp={}
            for lab,(lo,hi) in periods.items():
                l,r=span(lo,hi);pp[lab]=metric(nav[l:r],spy[start+l:start+r],d[l:r])
            result["metrics"].append(dict(model=k,scenario=tag,periods=pp,stock_scale=scale,core=floor,cap=cap,guard=guard,**st))
        print("SLX03E_MODEL",k,flush=True)
    for k,(_,_,_,_,_,control) in models.items():
        controls=set([control,"cash"])
        if k.startswith("signal_") and "matched_"+k[7:] in models:controls.add("matched_"+k[7:])
        for b in sorted(controls):
            if k==b:continue
            for tag in ("primary","cost30","recovery0"):
                ratio=pd.Series(np.log(curves[k,tag]/curves[b,tag]),index=d)
                by=ratio.diff().dropna().groupby(d[1:].year).sum()
                result["pairs"].append(dict(model=k,base=b,scenario=tag,positive_years=int((by>0).sum()),annual_log=float(by.mean()),bootstrap=bootstrap(ratio.resample("ME").last().diff().dropna()) if tag=="primary" else []))
                if tag=="primary":
                    vals=[]
                    for y in range(2006,2022):
                        l,r=span(str(y),str(y+4));vals.append(dict(start=y,annual_log=float((ratio.iloc[r-1]-ratio.iloc[l])/5)))
                    result["rolling"].append(dict(model=k,base=b,positive=sum(x["annual_log"]>0 for x in vals),n=len(vals),worst=min(vals,key=lambda x:x["annual_log"])))
    # All month-end starting points: 1-year peak-entry stress, ex-post classification diagnostic.
    p=gp;obs=[]
    for i in np.flatnonzero(monthly)[1:]:
        j=start+i
        if j+252>=len(dates):continue
        high=p[j-251:j+1].max()
        if p[j]>=.95*high:
            v=p[j:j+253]/p[j]
            obs.append(dict(date=str(d[i].date()),return_=float(v[-1]-1),worst_from_entry=float(v.min()-1),max_drawdown=float(np.min(v/np.maximum.accumulate(v)-1))))
    result["near_high_entry_stress"]=dict(n=len(obs),negative=sum(x["return_"]<0 for x in obs),loss20=sum(x["worst_from_entry"]<=-.2 for x in obs),worst=sorted(obs,key=lambda x:x["worst_from_entry"])[:5],note="overlapping month-end entries within 5% of trailing 252-session high, 252-session holding; descriptive only")
    pd.DataFrame({"__".join(k):v for k,v in curves.items()},index=d).to_csv(out/"slx03e_nav.csv.gz",compression="gzip")
    (out/"slx03e.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX03E_RESULT "+json.dumps(result,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
