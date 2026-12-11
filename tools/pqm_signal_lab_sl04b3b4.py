"""SL04B3/B4: preregistered paired research proxy, NOT R35 replication.
Frozen LOCK bridge supplies exact on/off execution state (collapse modes 1/2).
Annual common-eligible six-stock selections; no industry or LOCK mode switching.
R30-style month-end MA150 and 21d vol >45% half exposure, cash zero.
T+1 close execution; requested-target-change/December rebalance only.
Missing-held quote: same first-missing scenario as original research ledger,
100% immediate or 0% recovery, no claim of actual delisting settlement.
No parameter search. All sample previously seen.
"""
import argparse,hashlib,json
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl04b1 import augment,selections,PANEL_SHA
from pqm_signal_lab_sl02b import load_bridge

def replay(p,w,force,bp,recovery):
    n,c=p.shape
    ret=pd.DataFrame(p).ffill().pct_change(fill_method=None).fillna(0).to_numpy()
    acct=np.zeros(c+1);acct[-1]=10000.;old=np.zeros(c)
    nav=[];turn=[];exposure=[];costs=[];events=rejects=0;pnl=0.
    for i in range(n):
        bad=~np.isfinite(p[i])
        if i:
            miss=bad&(acct[:c]>1e-8)
            loss=float(acct[:c][miss].sum())
            events+=int(miss.sum());acct[:c][miss]=0.;acct[-1]+=loss*recovery
            pnl-=loss*(1-recovery)
            gain=acct[:c]*ret[i];acct[:c]+=gain;pnl+=float(gain.sum())
        total=float(acct.sum());fee=tr=0.
        if force[i] or np.max(np.abs(w[i]-old))>1e-11:
            old=w[i].copy();t=old.copy();rejects+=int((bad&(t>0)).sum());t[bad]=0.
            t=np.r_[t,1-t.sum()];after=total
            for _ in range(60):
                d=t*after-acct;tr=float(np.abs(d[:-1]).sum());a=total-bp/10000*tr
                if abs(a-after)<1e-10:after=a;break
                after=a
            tr=float(np.abs((t*after-acct)[:-1]).sum())
            fee=total-after;acct=t*after
            assert abs(fee-bp/10000*tr)<1e-6
        assert acct.min()>=-1e-7 and acct.sum()>0
        nav.append(float(acct.sum()));turn.append(tr/total);exposure.append(float(acct[:-1].sum()/acct.sum()));costs.append(fee)
    assert abs(10000+pnl-sum(costs)-nav[-1])<1e-5
    return np.array(nav),dict(events=events,rejected=rejects,turnover=float(sum(turn)),mean_exposure=float(np.mean(exposure)),fee_usd=float(sum(costs)))

def selftest():
    p=np.array([[10.,10.],[20.,10.],[np.nan,10.],[np.nan,10.]])
    w=np.array([[.5,0],[.5,0],[.5,0],[0,0]])
    f=np.array([False]*4)
    a,s=replay(p,w,f,0,1.);b,t=replay(p,w,f,0,0.)
    np.testing.assert_allclose(a,[10000,15000,15000,15000]);np.testing.assert_allclose(b,[10000,15000,5000,5000])
    assert s["events"]==t["events"]==1
    c,_=replay(p,w,f,10,1.);assert c[-1]<a[-1]
    print("PASS synthetic accounting, missing recovery, costs")

def metric(nav,spy,days):
    r=nav[1:]/nav[:-1]-1;m=spy[1:]/spy[:-1]-1
    cg=(nav[-1]/nav[0])**(252/len(r))-1
    dd=float(np.min(nav/np.maximum.accumulate(nav)-1))
    vol=float(np.std(r,ddof=1)*np.sqrt(252))
    return dict(cagr=float(cg),mdd=dd,vol=vol,sharpe_zero=float(r.mean()*252/vol) if vol>0 else None,calmar=float(cg/abs(dd)) if dd else None,beta=float(np.cov(r,m,ddof=1)[0,1]/np.var(m,ddof=1)),terminal=float(nav[-1]/nav[0]),sessions=len(r))

def bootstrap(x):
    x=np.asarray(x);n=len(x);rng=np.random.default_rng(20261212);res=[]
    for block in (6,12,24):
        draws=np.array([x[np.concatenate([(k+np.arange(block))%n for k in rng.integers(0,n,size=int(np.ceil(n/block)))])[:n]].mean()*12 for _ in range(2000)])
        res.append(dict(block=block,annual_log=float(x.mean()*12),lo=float(np.quantile(draws,.025)),hi=float(np.quantile(draws,.975)),nonpositive=float((draws<=0).mean())))
    return res

def main():
    p=argparse.ArgumentParser();p.add_argument("--root");p.add_argument("--panel");p.add_argument("--bridge");p.add_argument("--out");p.add_argument("--selftest",action="store_true");a=p.parse_args()
    if a.selftest:selftest();return
    selftest()
    assert hashlib.file_digest(open(a.panel,"rb"),"sha256").hexdigest()==PANEL_SHA
    panel=pd.read_csv(a.panel,parse_dates=["date"],float_precision="round_trip")
    assert len(panel)==156157 and panel.date.nunique()==313 and not panel.duplicated(["date","ticker"]).any()
    dates,names,px,spy,_,hashes=load(a.root);panel,err=augment(panel,dates,names,px,spy)
    f,meta=load_bridge(a.bridge);start=dates.get_loc(pd.Timestamp("1999-12-31"));ds=dates[start:]
    print('DATE_ALIGN',len(ds),len(f),str(ds.dtype),str(f.index.dtype),list(ds.difference(f.index)),list(f.index.difference(ds)),flush=True)
    assert len(ds)==len(f)==6540 and np.array_equal(ds.to_numpy(dtype='datetime64[ns]'),f.index.to_numpy(dtype='datetime64[ns]'))
    gate=f.execution.to_numpy()>0
    assert np.array_equal(gate[1:],f.signal.to_numpy()[:-1]>0)
    # Entire calendar 2000-25; no forward outcome field enters selection.
    ix={k:i for i,k in enumerate(names)};models=("raw6","resid_top30","resid_global","low_beta")
    picks={k:{} for k in models}
    for t,g0 in panel.groupby("date"):
        if t.month!=12 or t>=ds[-1]:continue
        g=g0[np.isfinite(g0.resid)&np.isfinite(g0.beta)&np.isfinite(g0.vol)]
        assert len(g)>=30 and len(g)/g0.universe.iloc[0]>=.90,(t,len(g),g0.universe.iloc[0])
        sel,_,_,_=selections(g)
        for k in models:picks[k][t]=[ix[v] for v in sel[k].ticker]
    assert all(len(v)==26 for v in picks.values())
    scenarios=[("ungated",False,False,False,10,1.),("gate",True,False,False,10,1.),("gate_ma",True,True,False,10,1.),("gate_vol",True,False,True,10,1.),("full",True,True,True,10,1.),("full_cost30",True,True,True,30,1.),("full_recovery0",True,True,True,10,0.),("gate_recovery0",True,False,False,10,0.)]
    metrics=[];curves={};weights_audit=[];periods={"full":("2000-01-01","2025-12-31"),"early":("2000-01-01","2009-12-31"),"mid":("2010-01-01","2019-12-31"),"recent":("2020-01-01","2025-12-31"),"common":("2008-01-01","2025-12-31")}
    for k in models:
        cols=sorted(set(sum(picks[k].values(),[])));idx={c:i for i,c in enumerate(cols)};pp=px[:,cols];c=len(cols)
        ff=pd.DataFrame(pp).ffill();ma=ff.rolling(150,min_periods=150).mean().to_numpy();ret=ff.pct_change(fill_method=None).fillna(0).to_numpy()
        months=ds.to_period("M");last=np.r_[months[1:]!=months[:-1],True];b=np.zeros(c);stock=np.ones(c);vf=1.
        base=np.zeros((len(ds),c));maw=base.copy();vw=base.copy();both=base.copy();force=np.zeros(len(ds),bool)
        for i,t in enumerate(ds[:-1]):
            j=start+i
            if last[i]:
                if t in picks[k]:
                    b=np.zeros(c);b[[idx[z] for z in picks[k][t]]]=1/6;force[i+1]=True
                valid=(b>0)&np.isfinite(pp[j])&np.isfinite(ma[j])&(ma[j]>0)
                stock[valid&(pp[j]<ma[j])]=.5;stock[valid&(pp[j]>ma[j])]=1.
                rr=ret[j-20:j+1]@b;v=float(rr.std(ddof=1)*np.sqrt(252));vf=.5 if v>.45 else 1.
            base[i+1]=b;maw[i+1]=b*stock;vw[i+1]=b*vf;both[i+1]=b*stock*vf
        assert np.allclose(base[1:].sum(axis=1),1.) and not base[0].any()
        for tag,g,m,v,bp,rec in scenarios:
            w=(both if m and v else maw if m else vw if v else base).copy()
            if g:w*=gate[:,None]
            assert (w>=0).all() and (w.sum(axis=1)<=1+1e-12).all()
            nav,st=replay(pp[start:],w,force&(w.sum(axis=1)>0),bp,rec)
            curves[(k,tag)]=nav
            row=dict(model=k,scenario=tag,**st,periods={})
            for label,(lo,hi) in periods.items():
                left=max(0,ds.searchsorted(pd.Timestamp(lo))-1);right=ds.searchsorted(pd.Timestamp(hi),side="right")
                row["periods"][label]=metric(nav[left:right],spy[start+left:start+right],ds[left:right])
            metrics.append(row)
    # Same-day prefix test: future price change must not affect past replay.
    testp=np.array([[10.],[12.],[14.],[16.]]);testw=np.array([[0.],[1.],[1.],[0.]])
    a0,_=replay(testp,testw,np.zeros(4,bool),10,1.);testp[3]*=100
    a1,_=replay(testp,testw,np.zeros(4,bool),10,1.);np.testing.assert_array_equal(a0[:3],a1[:3])
    pair=[];annual=[]
    for tag,*_ in scenarios:
        base=curves[("raw6",tag)]
        for k in models[1:]:
            nav=curves[(k,tag)];x=pd.Series(np.log(nav/base),index=ds);daily=x.diff().dropna()
            monthly=x.resample("ME").last().diff().dropna()
            by=daily.groupby(daily.index.year).sum()
            pair.append(dict(model=k,scenario=tag,annual_log=float(daily.mean()*252),positive_years=int((by>0).sum()),years=len(by),bootstrap=bootstrap(monthly) if tag in ("gate","full") else [],risk_on_prior_log=float(daily[gate[:-1]].sum()),risk_off_prior_log=float(daily[~gate[:-1]].sum())))
            annual.extend(dict(model=k,scenario=tag,year=int(y),log_excess=float(z)) for y,z in by.items())
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    pd.DataFrame({f"{k}_{t}":v for (k,t),v in curves.items()},index=ds).to_csv(out/"sl04b3b4_nav.csv.gz",compression="gzip")
    pd.DataFrame(annual).to_csv(out/"sl04b3b4_annual.csv",index=False)
    result=dict(status="EXPLORATORY_SEEN_SAMPLE",metrics=metrics,pair=pair,annual=annual,gate_days=int(gate.sum()),fixture_sha=meta["summary"]["fixture_sha256"],panel_sha=PANEL_SHA,hashes=hashes,residual_recompute_error=err,limits=["Frozen on/off execution only, not R35 LOCK basket mode, A3+B3 or industry constraints.","Cash zero for every model; R30-style MA150 uses warmup, forward-filled historical means, state retained on unavailable quote; 21d basket vol >45% halves exposure.","Annual 252-session rank (not exact 12-calendar-month), common residual-eligible pool. Execution at next close, no forward return used for eligibility.","First missing held quote forced cash settlement at 100% or zero last marked value, not legal proceeds; no delay modeled.","Bootstrap retrospective only, not independent OOS."])
    (out/"sl04b3b4.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SL04B3B4_RESULT "+json.dumps(result,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
