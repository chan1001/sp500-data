"""SLX21 cash-relative reserve competition, frozen R35 and independent equity sleeves.
No new data downloads, no parameter tuning after results. 3 reserve assets: GLD, IEF, SHY.
"""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd,duckdb
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_sl04b3b4 import metric,bootstrap
from pqm_signal_lab_slx03c2 import cash_series
from pqm_signal_lab_slx16 import allocate_verified,tests as base_tests
from pqm_signal_lab_slx17b import combine
def ledger(p,assets,w,target,annual,monthly,bp,recovery,cash,verified=None):
    verified=verified or {};verified_events=0
    assert np.isfinite(assets).all() and (assets>0).all() and (target>=0).all() and (target.sum(axis=1)<=.5+1e-12).all()
    n,c=p.shape;k=assets.shape[1]
    r=pd.DataFrame(p).ffill().pct_change(fill_method=None).fillna(0).to_numpy()
    ar=np.vstack([np.zeros(k),assets[1:]/assets[:-1]-1])
    a=np.zeros(c);b=np.zeros(k);ca=10000.;old=np.zeros(c);oldt=np.zeros(k)
    nav=[];weights=[];turn=fees=pnl=0.;orders=0;stock_orders=0;missing=0
    for i in range(n):
        bad=~np.isfinite(p[i])
        if i:
            miss=bad&(a>1e-8);loss=float(a[miss].sum());proceeds=loss*recovery
            for col,mult in verified.get(i,[]):
                if miss[col]:proceeds+=a[col]*(mult-recovery);verified_events+=1
            missing+=int(miss.sum());a[miss]=0;ca+=proceeds;pnl+=proceeds-loss
            gain=a*r[i];g=b*ar[i];interest=ca*cash[i]
            a+=gain;b+=g;ca+=interest;pnl+=float(gain.sum()+g.sum()+interest)
        total=float(a.sum()+b.sum()+ca)
        stockevent=bool((annual[i] and w[i].sum()>0) or np.max(abs(w[i]-old))>1e-11)
        reserveevent=bool(i==1 or monthly[i] or np.max(abs(target[i]-oldt))>1e-11)
        tr=fee=0.
        if stockevent or reserveevent:
            before=a.copy()
            if stockevent:
                old=w[i].copy();t=old.copy();t[bad]=0
                budget=total
            else:
                budget=float(b.sum()+ca)
            after=budget
            for _ in range(60):
                na=t*after if stockevent else a
                reserve=after-na.sum() if stockevent else after
                nb=target[i]*reserve
                tr=float(abs(na-a).sum()+abs(nb-b).sum())
                new=budget-bp/10000*tr
                if abs(new-after)<1e-10:after=new;break
                after=new
            na=t*after if stockevent else a
            reserve=after-na.sum() if stockevent else after
            nb=target[i]*reserve
            tr=float(abs(na-a).sum()+abs(nb-b).sum());fee=budget-after
            assert abs(fee-bp/10000*tr)<1e-6
            orders+=int((abs(nb-b)>1e-7).sum());stock_orders+=int((abs(na-a)>1e-7).sum())
            a=na;b=nb;ca=reserve-b.sum()
            if not stockevent:np.testing.assert_array_equal(a,before)
        oldt=target[i].copy();turn+=tr/total;fees+=fee
        v=float(a.sum()+b.sum()+ca);assert min(ca,a.min(),b.min())>=-1e-7 and v>0
        nav.append(v);weights.append(b/v)
    assert abs(10000+pnl-fees-nav[-1])<1e-4
    z=np.asarray(weights)
    return np.asarray(nav),dict(turnover=turn,fees=fees,reserve_orders=orders,stock_orders=stock_orders,missing_events=missing,verified_events=verified_events,mean_shy=float(z[:,2].mean()),max_total_reserve_assets=float(z.sum(axis=1).max()),mean_gold=float(z[:,0].mean()),mean_bond=float(z[:,1].mean()),max_gold=float(z[:,0].max()),max_bond=float(z[:,1].max()))

def signals(p,dates,start,cash):
    d=dates[start:];mo=d.to_period("M");wk=d.to_period("W-FRI")
    last=np.r_[mo[1:]!=mo[:-1],True];week=np.r_[wk[1:]!=wk[:-1],True]
    # Normalize cash index at beginning of 252-session warmup.
    ci=np.ones(len(p));ci[start-252:]=np.cumprod(1+cash[start-252:]);rel=p/ci[:,None]
    names=("cash","gold_always","gold_vote","gold_relative12","gold_relative_vote","gold_graded","gold_graded_stop","winner12_2","winner12_3","winner_multi_3","eligible_equal_3","shy_always","ief_always")
    out={k:np.zeros((len(d),3)) for k in names}
    state={};stop=False
    def v(x):return np.array([x,0.,0.])
    for i in range(len(d)-1):
        j=start+i
        if i==0 or last[i]:
            r12=np.log(rel[j]/rel[j-252]);r6=np.log(rel[j]/rel[j-126])
            ma=rel[j]>rel[j-199:j+1].mean(axis=0)
            rawvote=(p[j]>p[j-199:j+1].mean(axis=0)).astype(int)+(p[j]>p[j-126]).astype(int)+(p[j]>p[j-252]).astype(int)
            rvote=ma.astype(int)+(r12>0).astype(int)+(r6>0).astype(int)
            graded=.5 if rvote[0]==3 else .25 if rvote[0]==2 else 0.
            def winner(score,eligible,n):
                z=np.zeros(3);k=np.argmax(np.where(eligible[:n],score[:n],-np.inf))
                if eligible[k]:z[k]=.5
                return z
            eq=np.zeros(3);eligible=(r12>0)&ma
            if eligible.any():eq[eligible]=.5/eligible.sum()
            state={"cash":v(0),"gold_always":v(.5),"gold_vote":v(.5*(rawvote[0]>=2)),"gold_relative12":v(.5*(r12[0]>0)),"gold_relative_vote":v(.5*(rvote[0]>=2)),"gold_graded":v(graded),"winner12_2":winner(r12,r12>0,2),"winner12_3":winner(r12,r12>0,3),"winner_multi_3":winner(r12+2*r6,(r12>0)&(r12+2*r6>0),3),"eligible_equal_3":eq,"shy_always":np.array([0,0,.5]),"ief_always":np.array([0,.5,0])}
            # Reenter only at month-end with intact short-term relative trend and recovered drawdown.
            if rel[j,0]/rel[j-62:j+1,0].max()-1>-.10 and rel[j,0]>rel[j-62:j+1,0].mean():stop=False
        if i==0 or week[i] or last[i]:
            if rel[j,0]/rel[j-62:j+1,0].max()-1<=-.10 and rel[j,0]<rel[j-62:j+1,0].mean():stop=True
        state["gold_graded_stop"]=v(0 if stop else state["gold_graded"][0])
        for k,z in state.items():out[k][i+1]=z
    return out,np.r_[False,last[:-1]]
def tests():
    base_tests()
    p=np.array([[10.],[10.],[12.],[np.nan],[np.nan]]);g=np.array([1.,1.,2.,1.,1.])
    w=np.array([[0.],[.5],[.5],[.5],[.5]]);a=np.zeros(5,bool);m=np.array([False,False,True,True,False]);c=np.zeros(5);q=np.array([0.,.5,.5,0.,0.])
    for bp in (0,10,30):
        x,st=ledger(p,np.column_stack([g,np.ones(5),np.ones(5)]),w,np.column_stack([q,np.zeros(5),np.zeros(5)]),a,m,bp,0,c,{3:[(0,1.1)]})
        y,_,_,_=allocate_verified(p,g,w,q,a,m,bp,0,c,verified={3:[(0,1.1)]})
        np.testing.assert_allclose(x,y,rtol=1e-12);assert st["verified_events"]==1
    d=pd.bdate_range("2000-01-01",periods=650);p=np.exp(np.arange(650)[:,None]*np.array([[.001,.002,.0001]]));c=np.full(650,.00015)
    a,_=signals(p,d,300,c);p[401:]*=.1;b,_=signals(p,d,300,c)
    for k in a:np.testing.assert_array_equal(a[k][:102],b[k][:102]);assert (a[k].sum(axis=1)<=.5+1e-12).all()
    assert np.all(a["winner12_3"][1:,1]==.5)
    print("PASS verified ledger parity, 3-asset budget and signal causality")
def main():
    p=argparse.ArgumentParser()
    for k in ("root","out"):p.add_argument("--"+k,required=True)
    a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True);tests()
    dates,names,px,spy,m,hashes=load(a.root);f,meta=load_bridge("evidence/sl02b_frozen_state_bridge.json");t,tm=decode_targets("evidence/sl03b2_frozen_target_bridge.json","evidence/sl02b_frozen_state_bridge.json")
    ds=dates[dates>=pd.Timestamp("1999-12-31")];assert np.array_equal(ds.to_numpy(dtype="datetime64[ns]"),f.index.to_numpy(dtype="datetime64[ns]"))
    ix={k:i for i,k in enumerate(names)};start=dates.get_loc(pd.Timestamp("2009-12-31"));d=dates[start:];n=len(d)-1
    cash,cm=cash_series(dates,out);assert np.isfinite(cash[start-252:]).all()
    with duckdb.connect(":memory:") as c:
        c.read_parquet(str(Path(a.root)/"data/prices.parquet")).create_view("p")
        q=c.execute("SELECT date,ticker,adj_close FROM p WHERE ticker IN ('GLD','IEF','SHY') AND isfinite(adj_close) AND adj_close>0 AND coalesce(source,'')<>'carried-patch' ORDER BY date").df()
    q.date=pd.to_datetime(q.date);assert not q.duplicated(['date','ticker']).any()
    gp=q.pivot(index="date",columns="ticker",values="adj_close").reindex(index=dates,columns=["GLD","IEF","SHY"]).to_numpy();assert np.isfinite(gp[start-252:]).all()
    cols=sorted({ix[k] for k in t.ticker});u={j:i for i,j in enumerate(cols)}
    cw=np.zeros((len(ds),len(cols)))
    for r in t.itertuples(index=False):cw[ds.get_loc(pd.Timestamp(r.date))+1,u[ix[r.ticker]]]=r.w
    np.testing.assert_allclose(cw[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],atol=1e-12,rtol=0)
    cw=cw[ds.get_loc(d[0]):].copy();cw[0]=0
    audit=json.loads(Path("evidence/slx15d_exit_audit_20261212.json").read_text())["result"]["rows"]
    terms=json.loads(Path("evidence/slx15d_primary_cash_terms_20261212.json").read_text())["cases"];verified={}
    for x in terms:
        e=next(r for r in audit if r["ticker"]==x["ticker"] and r["last"]==x["last"]);j=ix[e["ticker"]]
        if j in u:verified.setdefault(dates.get_loc(pd.Timestamp(e["gap"]))-start,[]).append((u[j],x["cash"]/x["raw_close"]))
    old=pd.read_csv("lab19/results/nav.csv.gz",index_col=0,parse_dates=True)
    assert old.index.is_unique and np.array_equal(old.index.to_numpy(dtype="datetime64[ns]"),d.to_numpy(dtype="datetime64[ns]")), (str(old.index),str(d))
    old.index=d

    prior=pd.read_csv("lab20/results/nav.csv.gz",index_col=0,parse_dates=True);assert np.array_equal(prior.index.to_numpy(dtype="datetime64[ns]"),d.to_numpy(dtype="datetime64[ns]"))
    actual=gp[start:].copy();real=(actual[-1]/actual[0])**(252/n)-1
    flat=actual.copy();flat[:,0]*=np.exp(-np.log1p(real[0])/252*np.arange(len(d)))
    bear=actual.copy();bear[:,0]*=np.exp((np.log1p(-.042691890473025795)-np.log1p(real[0]))/252*np.arange(len(d)))
    h=pd.read_csv("evidence/inputs/pink_sheet_gold_monthly_1971_2025.csv").set_index("Date").Price.loc["1979-12":"1995-12"];assert len(h)==193
    lr=np.diff(np.log(h.to_numpy()));mo=d[1:].to_period("M");unique=mo.unique();assert len(unique)==192
    steps=np.zeros(n)
    for i,m0 in enumerate(unique):
        mask=mo==m0;steps[mask]=lr[i]/mask.sum()
    transplant=actual.copy();transplant[:,0]=actual[0,0]*np.r_[1.,np.exp(np.cumsum(steps))]
    joint=transplant.copy()
    for col,tgt in ((1,-.03),(2,-.01)):joint[:,col]*=np.exp((np.log1p(tgt)-np.log1p(real[col]))/252*np.arange(len(d)))
    paths={"actual":actual,"flat":flat,"bear":bear,"transplant":transplant,"joint":joint}
    periods={"full":("2010","2025"),"pre2024":("2010","2023"),"early":("2010","2016"),"late":("2017","2025"),"2022":("2022","2022")}
    def mp(nav):
        result={}
        for key,(lo,hi) in periods.items():
            l=max(0,d.searchsorted(pd.Timestamp(lo+"-01-01"))-1);r=d.searchsorted(pd.Timestamp(hi+"-12-31"),side="right")
            result[key]=metric(nav[l:r],spy[start+l:start+r],d[l:r])
        return result
    curves={};records=[];pairs=[];parity={}
    sleeves={"R35":None,"SPY":"SPY","price":"raw_all","cash_assets":"cash_assets_prior365","cash_blend":"cash_assets_blend_prior365"}
    for path,p0 in paths.items():
        whole=gp.copy();whole[start:]=p0;ss,monthly=signals(whole,dates,start,cash);annual=monthly&np.r_[False,d.month[:-1]==12]
        scenarios=[("primary",10,1.),("cost30",30,1.)]+([("unresolved_zero",10,0.)] if path=="actual" else [])
        for sc,bp,rec in scenarios:
            for k,z in ss.items():
                nav,st=ledger(px[start:,cols],p0,cw,z,annual,monthly,bp,rec,cash[start:],verified)
                if path=="actual" and k in ("cash","gold_always","gold_vote"):
                    alias={"cash":"cash","gold_always":"dynamic_always","gold_vote":"dynamic_vote"}[k]
                    base=prior["actual__R35_"+alias+"__"+sc].to_numpy();np.testing.assert_allclose(nav,base,rtol=1e-12,atol=1e-7)
                    parity[k+"_"+sc]=float(np.max(abs(nav-base)))
                for name,s in sleeves.items():
                    if s is None:x=nav;info=st
                    else:x,fee=combine(nav,old[s+"__"+sc].to_numpy(),annual,bp);info={"transfer_fee":fee}
                    curves[path,name,k,sc]=x;records.append(dict(path=path,equity=name,model=k,scenario=sc,periods=mp(x),**info))
            print("SLX21_PATH",path,sc,flush=True)
    def rolling(x,y,months):
        a=pd.Series(x,index=d).resample("ME").last();b=pd.Series(y,index=d).resample("ME").last()
        u=(a/a.shift(months))**(12/months)-1;v=(b/b.shift(months))**(12/months)-1;z=(u-v).dropna()
        return dict(n=len(z),win=float((z>1e-12).mean()),median_delta=float(z.median()),worst_delta=float(z.min()),min_cagr=float(u.dropna().min()))
    for (path,e,k,sc),x in curves.items():
        if path!="actual" or sc!="primary" or k=="cash":continue
        for base in ("cash","gold_vote"):
            if k==base:continue
            y=curves[path,e,base,sc];ratio=pd.Series(np.log(x/y),index=d);a0=ratio.diff().dropna().groupby(d[1:].year).sum()
            pairs.append(dict(equity=e,model=k,base=base,annual_log=float(a0.mean()),wins=int((a0>1e-12).sum()),bootstrap=bootstrap(ratio.resample("ME").last().diff().dropna()),roll3=rolling(x,y,36),roll5=rolling(x,y,60)))
    res=dict(n=len(records),parity=parity,paths={k:((v[-1]/v[0])**(252/n)-1).tolist() for k,v in paths.items()},records=records,pairs=pairs,limits=["2010-2025 seen sample, frozen R35 proxy and SLX19 sleeves, no exact RSI70 or new stock selections. GLD, IEF, SHY compete for at most 50% of free reserve at rebalance; weight can drift. Monthly close signals next-session close; stop evaluated weekly/month-end, reentry month-end. Synthetic joint path not actual historical joint returns; warmup actual. Cash lagged T-bill proxy not executable money fund, not daily T-bill index. Six verified exit terms only; others last mark or zero. Rolling windows overlap; not independent tests. No tax."])
    (out/"result.json").write_text(json.dumps(res,indent=2,allow_nan=False))
    pd.DataFrame({"__".join(k):v for k,v in curves.items()},index=d).to_csv(out/"nav.csv.gz",compression="gzip")
    # Compact log summary, full results sealed on branch.
    summary=[]
    for e in sleeves:
        for k in ss:
            rr=[r for r in records if r["equity"]==e and r["model"]==k]
            a0=next(r for r in rr if r["path"]=="actual" and r["scenario"]=="primary")
            costs=[r["periods"]["full"] for r in rr if r["scenario"]=="cost30"]
            zero=next(r["periods"]["full"] for r in rr if r["path"]=="actual" and r["scenario"]=="unresolved_zero")
            q=next((r for r in pairs if r["equity"]==e and r["model"]==k and r["base"]=="cash"),None)
            summary.append(dict(e=e,k=k,full=a0["periods"]["full"],pre2024=a0["periods"]["pre2024"]["cagr"],year2022=a0["periods"]["2022"]["cagr"],min_cagr=min(r["cagr"] for r in costs),worst_dd=min(r["mdd"] for r in costs),min_calmar=min(r["calmar"] for r in costs),zero=zero,roll3=q["roll3"] if q else None,roll5=q["roll5"] if q else None,annual_log=q["annual_log"] if q else None,ci12=next((r for r in q["bootstrap"] if r["block"]==12),None) if q else None,weights={k:a0.get(k) for k in ("mean_gold","mean_bond","mean_shy","reserve_orders")}))
    print("SLX21_RESULT "+json.dumps(dict(n=res["n"],parity=parity,paths=res["paths"],summary=summary),separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
