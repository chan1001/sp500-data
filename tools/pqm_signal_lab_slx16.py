"""SLX16: daily portfolio architecture test using fixed SLX15 candidates.
Frozen aggregate R35 exposure, not production RSI70 and not challenger-specific R35 stops.
All data seen; no parameter search, no production changes.
"""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd,duckdb
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_sl04b3b4 import metric,bootstrap
from pqm_signal_lab_slx03c2 import cash_series
from pqm_signal_lab_slx03e import allocate
from pqm_signal_lab_slx07 import daily_flags
from pqm_signal_lab_slx15_eval import load_quarter,select
from pqm_signal_lab_slx14a import rank,finite
def allocate_verified(p,gold,w,desired,annual,monthly,bp,recovery,cash,floor=0.,cap=1.,guard=False,verified=None):
    n,c=p.shape;verified=verified or {};verified_events=0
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
            miss=bad&(acct>1e-8);loss=float(acct[miss].sum());proceeds=loss*recovery
            for col,mult in verified.get(i,[]):
                if miss[col]:proceeds+=acct[col]*(mult-recovery);verified_events+=1
            acct[miss]=0;ca+=proceeds
            events+=int(miss.sum());stockpnl+=proceeds-loss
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
    return np.array(nav),dict(turnover=float(sum(turn)),fee_usd=fee_sum,stock_orders=stock_count,gold_orders=gold_count,missing_events=events,verified_events=verified_events,rejected=rejects,mean_gold=float(np.mean(weights)),max_gold=float(max(weights)),cap_breach_days=breaches,guard_trades=guard_trades,direct_gold_excess=float(sum(direct))),np.array(weights),np.array(direct)

def tests():
    p=np.array([[10.,10.],[10.,10.],[12.,11.],[np.nan,12.],[np.nan,13.]])
    w=np.array([[0.,0.],[.5,.5],[.5,.5],[.5,.5],[.5,.5]])
    g=np.ones(len(p));a=np.zeros(len(p),bool);c=np.zeros(len(p))
    x,s,_,_=allocate(p,g,w,c,a,a,10,1,c);y,t,_,_=allocate_verified(p,g,w,c,a,a,10,1,c)
    np.testing.assert_allclose(x,y);assert s["missing_events"]==t["missing_events"]
    z,zz,_,_=allocate_verified(p,g,w,c,a,a,0,0,c,verified={3:[(0,1.1)]})
    np.testing.assert_allclose(z,[10000,10000,11500,12600,13100]);assert zz["verified_events"]==1
    print("PASS cash settlement accounting and original ledger parity")
def selections(panel,dates,names,px,m,d):
    groups={y:[r for r in panel if r["year"]==y] for y in range(2009,2026)}
    assert all(len(z)==30 for z in groups.values())
    ix={k:i for i,k in enumerate(names)}
    picks={};details=[]
    # Candidate choices frozen in SLX15; no search over weights.
    specs={"cash_margin":("cash_ttm_margin_change","broad"),"profit":("profit_ttm_change","strict"),"accel":("profit_q_accel","broad")}
    for year in range(2009,2025):
        a=groups[year];t=pd.Timestamp(a[0]["date"]);j=dates.get_loc(t)
        assert t==d[d.year==year][-1]
        assert all(r["date"]==a[0]["date"] for r in a)
        ids=m[m.date==t].col_id.to_numpy(int);q=px[j-252:j+1,ids];ok=np.isfinite(q).all(axis=0);ids=ids[ok];q=q[:,ok]
        top=ids[np.lexsort((ids,-(q[-1]/q[0]-1)))[:30]]
        assert set(names[k] for k in top)=={r["ticker"] for r in a}
        for r in a:assert abs(r["mom"]-(px[j,ix[r["ticker"]]]/px[j-252,ix[r["ticker"]]]-1))<1e-10
        raw=sorted(a,key=lambda r:(-r["mom"],r["ticker"]))[:6]
        m12=rank(a,lambda r:r["mom"]);m6=rank(a,lambda r:px[j,ix[r["ticker"]]]/px[j-126,ix[r["ticker"]]]-1)
        dual=sorted(a,key=lambda r:(-(m12[r["ticker"]]+m6[r["ticker"]]),r["ticker"]))[:6]
        chosen={"raw":raw,"dual":dual};active={}
        for k,(fac,tier) in specs.items():
            chosen[k],on,n=select(a,fac,tier,.25,18,"blend");active[k]=dict(on=on,n=n)
            pool=[r for r in a if finite(r["change"].get(fac)) and (tier=="broad" or r["level"] in ("primary","two_source"))]
            # Fundamental-only challenger WITHIN high momentum Top30, not global independent factor.
            if len(pool)>=18:
                chosen["only_"+k]=sorted(pool,key=lambda r:(-r["change"][fac],r["ticker"]))[:6]
            else:chosen["only_"+k]=raw
        picks[year]={k:[ix[r["ticker"]] for r in v] for k,v in chosen.items()}
        details.append(dict(year=year,active=active,**{k:[r["ticker"] for r in v] for k,v in chosen.items()}))
    return picks,details
def main():
    p=argparse.ArgumentParser()
    for k in ("root","bridge","targets","panel","out"):p.add_argument("--"+k,required=True)
    p.add_argument("--mode",choices=("overlay","independent"),required=True);a=p.parse_args();tests()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    dates,names,px,spy,m,hashes=load(a.root);f,meta=load_bridge(a.bridge);t,tm=decode_targets(a.targets,a.bridge)
    ds=dates[dates>=pd.Timestamp("1999-12-31")];assert np.array_equal(ds.to_numpy(dtype="datetime64[ns]"),f.index.to_numpy(dtype="datetime64[ns]"))
    start=dates.get_loc(pd.Timestamp("2009-12-31"));d=dates[start:];cr,cm=cash_series(dates,out)
    assert np.isfinite(cr[start-252:]).all()
    with duckdb.connect(":memory:") as c:
        c.read_parquet(str(Path(a.root)/"data/prices.parquet")).create_view("p")
        q=c.execute("SELECT date,adj_close FROM p WHERE ticker='GLD' AND isfinite(adj_close) AND adj_close>0 AND coalesce(source,'')<>'carried-patch' ORDER BY date").df()
    q.date=pd.to_datetime(q.date);gp=q.set_index("date").adj_close.reindex(dates).to_numpy();assert np.isfinite(gp[start-252:]).all()
    panel=load_quarter(Path(a.panel));assert len(panel)==510 and len({(r["date"],r["ticker"]) for r in panel})==510
    picks,detail=selections(panel,dates,names,px,m,d)
    ix={k:i for i,k in enumerate(names)}
    used=sorted(set(ix[k] for k in t.ticker)|{i for v in picks.values() for z in v.values() for i in z});u={i:j for j,i in enumerate(used)}
    champ=np.zeros((len(ds),len(used)))
    for r in t.itertuples(index=False):champ[ds.get_loc(pd.Timestamp(r.date))+1,u[ix[r.ticker]]]=r.w
    np.testing.assert_allclose(champ[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],atol=1e-12,rtol=0)
    cw=champ[ds.get_loc(d[0]):].copy();cw[0]=0;del champ
    exp=cw.sum(axis=1);flags,monthly=daily_flags(gp,dates,start)
    annual=monthly&np.r_[False,d.month[:-1]==12]
    # Cohort formation at previous December close, execute following session close.
    weights={k:np.zeros_like(cw) for k in picks[2009]}
    for i in range(1,len(d)):
        year=d[i-1].year if d[i-1].month==12 and d[i-1].year<d[i].year else d[i].year-1
        for k,v in weights.items():v[i,[u[j] for j in picks[year][k]]]=1/6
    for w in weights.values():np.testing.assert_allclose(w[1:].sum(axis=1),1,atol=1e-12)
    # Only original six verified pure cash events, at first missing session.
    audit=json.loads(Path("evidence/slx15d_exit_audit_20261212.json").read_text())["result"]["rows"]
    cash=json.loads(Path("evidence/slx15d_primary_cash_terms_20261212.json").read_text())["cases"]
    verified={}
    for x in cash:
        e=next(r for r in audit if r["ticker"]==x["ticker"] and r["last"]==x["last"])
        k=dates.get_loc(pd.Timestamp(e["gap"]))-start;col=ix[e["ticker"]]
        assert not np.isfinite(px[start+k,col]) and np.isfinite(px[start+k-1,col])
        if col in u:verified.setdefault(k,[]).append((u[col],x["cash"]/x["raw_close"]))
    eq={"R35":cw}
    if a.mode=="overlay":
        for k in ("raw","dual","cash_margin","profit","accel"):
            eq[k]=weights[k]*exp[:,None];eq["mix_"+k]=.75*cw+.25*eq[k]
        for k,w in eq.items():np.testing.assert_allclose(w.sum(axis=1),exp,atol=1e-12)
    else:
        for k in ("raw","dual","cash_margin","profit","accel","only_cash_margin","only_profit"):
            eq[k]=weights[k]
    periods={"full":("2010","2025"),"early":("2010","2016"),"late":("2017","2025"),"pre2024":("2010","2023"),"recent":("2024","2025"),"2022":("2022","2022")}
    def span(lo,hi):return max(0,d.searchsorted(pd.Timestamp(lo+"-01-01"))-1),d.searchsorted(pd.Timestamp(hi+"-12-31"),side="right")
    curves={};records=[];pairs=[]
    scenarios=[("primary",10,1.),("cost30",30,1.),("unresolved_zero",10,0.)]
    def record(k,g,sc,nav,st,**extra):
        mp={lab:metric(nav[l:r],spy[start+l:start+r],d[l:r]) for lab,(lo,hi) in periods.items() for l,r in [span(lo,hi)]}
        records.append(dict(model=k,gold=g,scenario=sc,periods=mp,**st,**extra))
        curves[k,g,sc]=nav
    for k,w in eq.items():
        active=w.any(axis=0);p0=px[start:,used][:,active];w0=w[:,active];cols=np.flatnonzero(active);loc={j:i for i,j in enumerate(cols)}
        vv={i:[(loc[j],r) for j,r in z if j in loc] for i,z in verified.items()}
        for g,frac in (("cash",np.zeros(len(d))),("vote",.5*flags["vote2"])):
            if a.mode=="independent" and k!="R35" and g=="vote":continue
            for sc,bp,rec in scenarios:
                nav,st,_,_=allocate_verified(p0,gp[start:],w0,frac,annual,monthly,bp,rec,cr[start:],verified=vv)
                record(k,g,sc,nav,st,mean_stock_target=float(w.sum(axis=1).mean()))
        print("SLX16_MODEL",a.mode,k,flush=True)
    if a.mode=="independent":
        # Independent capital sleeve: each ledger trades separately, reset 75/25
        # on first session close each year, fee on external sleeve transfer.
        # R35 includes vote; challenger fully equity, cash after exit.
        def combine(x,y,bp):
            x0,y0=7500.,2500.;v=[x0+y0];trans=0.;fee=0.
            for i in range(1,len(x)):
                x0*=x[i]/x[i-1];y0*=y[i]/y[i-1]
                if annual[i]:
                    total=x0+y0;move=abs(y0-.25*total);f0=2*bp/10000*move;total-=f0
                    x0=.75*total;y0=.25*total;trans+=move;fee+=f0
                v.append(x0+y0)
            return np.array(v),dict(sleeve_transfer_usd=trans,sleeve_transfer_fee=fee)
        for k in ("raw","dual","cash_margin","profit","accel","only_cash_margin","only_profit"):
            for sc,bp,_ in scenarios:
                x=curves["R35","vote",sc];y=curves[k,"cash",sc];nav,st=combine(x,y,bp)
                record("separate_"+k,"vote_R35",sc,nav,st,monthly_corr=float(np.corrcoef(pd.Series(x,index=d).resample("ME").last().pct_change().dropna(),pd.Series(y,index=d).resample("ME").last().pct_change().dropna())[0,1]))
    for (k,g,sc),v in curves.items():
        if k=="R35":continue
        if a.mode=="overlay":
            bases=["R35","mix_raw"] if k.startswith("mix_") else ["R35","raw"]
            gg=g
        elif k.startswith("separate_"):bases=["R35","separate_raw"];gg="vote_R35"
        else:bases=["raw"];gg="cash"
        for b in set(bases)-{k}:
            bg="vote" if b=="R35" and gg=="vote_R35" else gg
            if (b,bg,sc) not in curves:continue
            ratio=pd.Series(np.log(v/curves[b,bg,sc]),index=d);by=ratio.diff().dropna().groupby(d[1:].year).sum()
            pairs.append(dict(model=k,base=b,gold=g,scenario=sc,annual_log=float(by.mean()),positive_years=int((by>0).sum()),bootstrap=bootstrap(ratio.resample("ME").last().diff().dropna()) if sc=="primary" else []))
    res=dict(mode=a.mode,hashes=hashes,fixture_sha=meta["summary"]["fixture_sha256"],cash_source=cm,metrics=records,pairs=pairs,selections=detail,verified_n=sum(len(v) for v in verified.values()),limits=["2010-2025 all seen. R35 frozen requested targets, not exact production RSI70. Overlay challengers share aggregate R35 stock target only, not individual stops or sector constraints. Pooled weights rebalance on aggregate target change; separate sleeves trade independently and rebalance capital annually with approximate transfer cost. Independent fundamental ranking restricted to Top30 momentum, NOT broad-market independent alpha. Six verified cash-only exits applied at missing quote; other recovery last mark or zero; no actual stock consideration. No tax, price slippage beyond proportional costs."])
    (out/"result.json").write_text(json.dumps(res,indent=2,allow_nan=False));pd.DataFrame({"__".join(k):v for k,v in curves.items()},index=d).to_csv(out/"nav.csv.gz",compression="gzip")
    print("SLX16_RESULT "+json.dumps(res,separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
