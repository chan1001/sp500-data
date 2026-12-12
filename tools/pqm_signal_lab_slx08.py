"""SLX08: reserve asset competition, fixed hypotheses, research only.
Same stock targets and calendar as SLX07. T close signal / next close execution.
Reserve-only trades cannot touch stocks. No leverage or lookahead.
"""
import argparse,json
from pathlib import Path
import duckdb,numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_sl04b3b4 import metric,bootstrap
from pqm_signal_lab_slx03c2 import cash_series
from pqm_signal_lab_slx03e import allocate
from pqm_signal_lab_slx04 import features
ROOT=Path(__file__).resolve().parents[1]

def ledger(p,assets,w,target,annual,monthly,bp,recovery,cash):
    n,c=p.shape;k=assets.shape[1]
    r=pd.DataFrame(p).ffill().pct_change(fill_method=None).fillna(0).to_numpy()
    ar=np.vstack([np.zeros(k),assets[1:]/assets[:-1]-1])
    a=np.zeros(c);b=np.zeros(k);ca=10000.;old=np.zeros(c);oldt=np.zeros(k)
    nav=[];weights=[];turn=fees=pnl=0.;orders=0;stock_orders=0;missing=0
    for i in range(n):
        bad=~np.isfinite(p[i])
        if i:
            loss=float(a[bad].sum());missing+=int((bad&(a>1e-8)).sum());a[bad]=0;ca+=loss*recovery;pnl-=loss*(1-recovery)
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
    return np.asarray(nav),dict(turnover=turn,fees=fees,reserve_orders=orders,stock_orders=stock_orders,missing_events=missing,mean_gold=float(z[:,0].mean()),mean_bond=float(z[:,1].mean()),max_gold=float(z[:,0].max()),max_bond=float(z[:,1].max()))

def signals(p,dates,start,cash):
    d=dates[start:];mo=d.to_period("M");last=np.r_[mo[1:]!=mo[:-1],True]
    labels=("gold50","bond50","fixed_mix","gold_vote","gold_relative","winner12","winner_multi","eligible_equal","cash")
    out={k:np.zeros((len(d),2)) for k in labels}
    state={}
    for i in range(len(d)-1):
        if i==0 or last[i]:
            j=start+i
            ret=np.log(p[j]/p[j-252]);r6=np.log(p[j]/p[j-126])
            rf=np.log1p(cash[j-251:j+1]).sum();rf6=np.log1p(cash[j-125:j+1]).sum()
            ma=p[j]>p[j-199:j+1].mean(axis=0)
            vote=ma.astype(int)+(r6>0).astype(int)+(ret>0).astype(int)>=2
            ex=ret-rf;ex6=r6-rf6
            multi=(ex+2*ex6)/2
            win=np.zeros(2);winm=np.zeros(2);equal=np.zeros(2)
            z=np.argmax(ex);zm=np.argmax(multi)
            if ex[z]>0:win[z]=.5
            if multi[zm]>0 and ex[zm]>0:winm[zm]=.5
            eligible=(ex>0)&ma
            if eligible.any():equal[eligible]=.5/eligible.sum()
            state={"gold50":[.5,0],"bond50":[0,.5],"fixed_mix":[.25,.25],"gold_vote":[.5*vote[0],0],"gold_relative":[.5*(ex[0]>0),0],"winner12":win,"winner_multi":winm,"eligible_equal":equal,"cash":[0,0]}
        for k,v in state.items():out[k][i+1]=v
    return out,np.r_[False,last[:-1]]

def tests():
    p=np.array([[10.],[10.],[12.],[13.]])
    g=np.array([1.,1.,2.,1.]);z=np.column_stack([g,np.ones(4)])
    w=np.array([[0.],[.5],[.5],[.5]]);a=np.zeros(4,bool);m=np.array([False,False,True,True]);c=np.zeros(4)
    q=np.array([0.,.5,.5,0.]);t=np.column_stack([q,np.zeros(4)])
    for bp in (0,10,30):
        n,s=ledger(p,z,w,t,a,m,bp,1,c);v,_,_,_=allocate(p,g,w,q,a,m,bp,1,c)
        np.testing.assert_allclose(n,v,rtol=1e-12);assert s["stock_orders"]==1
    d=pd.bdate_range("2000-01-01",periods=650);p=np.exp(np.arange(650)[:,None]*np.array([[.001,.002]]));cash=np.zeros(650)
    s,_=signals(p,d,300,cash);q=p.copy();q[401:]*=.3;b,_=signals(q,d,300,cash)
    for k in s:np.testing.assert_array_equal(s[k][:102],b[k][:102]);assert np.all(s[k].sum(axis=1)<=.5)
    assert np.all(s["winner12"][1:,1]==.5)
    print("PASS reserve ledger gold parity, asset isolation, signal prefix, allocation budget",flush=True)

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
        q=c.execute("SELECT date,ticker,adj_close FROM p WHERE ticker IN ('GLD','IEF') AND isfinite(adj_close) AND adj_close>0 AND coalesce(source,'')<>'carried-patch' ORDER BY date,ticker").df()
    q.date=pd.to_datetime(q.date);assert not q.duplicated(["date","ticker"]).any()
    gp=q.pivot(index="date",columns="ticker",values="adj_close").reindex(index=dates,columns=["GLD","IEF"]).to_numpy()
    start=dates.get_loc(pd.Timestamp("2005-12-30"));d=dates[start:];assert np.isfinite(gp[start-252:]).all()
    cr,cm=cash_series(dates,out);assert np.isfinite(cr[start-252:]).all()
    ix={k:i for i,k in enumerate(names)};champ=np.zeros((len(ds),len(names)))
    for r in t.itertuples(index=False):champ[ds.get_loc(pd.Timestamp(r.date))+1,ix[r.ticker]]=r.w
    np.testing.assert_allclose(champ[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],atol=1e-12,rtol=0)
    cw=champ[ds.get_loc(d[0]):].copy();cw[0]=0;del champ
    annual,_,_,monthly,_,sel=features(dates,names,px,spy,m,start)
    assert len(sel)==20
    eq={"R35":cw,"raw6m25":.75*cw+.25*annual["raw6m"]*cw.sum(axis=1)[:,None]};del annual
    force=monthly&np.r_[False,d.month[:-1]==12]
    actual=gp[start:];n=len(d)-1;real=(actual[-1]/actual[0])**(252/n)-1
    h=pd.read_csv(ROOT/"evidence/inputs/pink_sheet_gold_monthly_1971_2025.csv").set_index("Date").Price.loc["1979-12":"1999-12"]
    lr=np.diff(np.log(h.to_numpy()));mo=d[1:].to_period("M");unique=mo.unique();assert len(unique)==240
    steps=np.zeros(n)
    for i,m0 in enumerate(unique):mask=mo==m0;steps[mask]=lr[i]/mask.sum()
    transplant=actual.copy();transplant[:,0]=actual[0,0]*np.r_[1.,np.exp(np.cumsum(steps))]
    bondbear=actual.copy();bondbear[:,1]*=np.exp((np.log(.97)-np.log1p(real[1]))/252*np.arange(len(d)))
    joint=transplant.copy();joint[:,1]=bondbear[:,1]
    paths={"actual":actual,"gold_bear":transplant,"bond_bear":bondbear,"joint_bear":joint}
    periods={"full":("2006","2025"),"pre2024":("2006","2023"),"early":("2006","2011"),"mid":("2012","2018"),"late":("2019","2023"),"2022":("2022","2022"),"recent":("2024","2025")}
    def span(lo,hi):return max(0,d.searchsorted(pd.Timestamp(lo+"-01-01"))-1),d.searchsorted(pd.Timestamp(hi+"-12-31"),side="right")
    result=dict(status="OK",hashes=hashes,cash_source=cm,metrics=[],pairs=[],limits=["All history seen. Same 50% tactical reserve budget across noncash arms; no strategic floor. Gold and IEF actual ETF adjusted prices; cash lagged T-bill proxy. Synthetic gold transplant smooths monthly returns; bond bear retains daily variation but enforces -3% annual return. Actual warmup used. Not synchronous histories. First missing stock quote settlement hypothetical."])
    curves={}
    for lab,p in paths.items():
        full=gp.copy();full[start:]=p;flags,mo=signals(full,dates,start,cr);np.testing.assert_array_equal(mo,monthly)
        for ek,w in eq.items():
            active=w.any(axis=0);w0=w[:,active]
            for model,target in flags.items():
                if lab!="actual" and model=="cash":continue
                for bp,rec in ((10,1.),(30,1.),(10,0.)) if lab=="actual" else ((10,1.),(30,1.)):
                    nav,st=ledger(px[start:,active],p,w0,target,force,monthly,bp,rec,cr[start:])
                    mp={}
                    for per,(lo,hi) in periods.items():
                        if lab!="actual" and per!="full":continue
                        l,r=span(lo,hi);mp[per]=metric(nav[l:r],spy[start+l:start+r],d[l:r])
                    result["metrics"].append(dict(path=lab,equity=ek,model=model,bp=bp,recovery=rec,periods=mp,**st))
                    if lab=="actual" and bp==10 and rec==1:curves[ek,model]=nav
                print("SLX08_MODEL",lab,ek,model,flush=True)
    for (ek,k),v in curves.items():
        if k=="cash":continue
        for base in ("cash","gold50"):
            if k==base:continue
            ratio=pd.Series(np.log(v/curves[ek,base]),index=d)
            by=ratio.diff().dropna().groupby(d[1:].year).sum()
            result["pairs"].append(dict(equity=ek,model=k,base=base,positive_years=int((by>0).sum()),annual_log=float(by.mean()),bootstrap=bootstrap(ratio.resample("ME").last().diff().dropna())))
    (out/"slx08.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX08_RESULT "+json.dumps(result,separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
