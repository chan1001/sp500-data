"""SLX22A: risk budgets and capital allocation on sealed net-of-cost sleeve NAVs.
No new stock picks, no leverage, no daily trading in production.
"""
import argparse,json
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl04b3b4 import metric,bootstrap
from pqm_signal_lab_slx03c2 import cash_series
def weights(r,mode):
    cov=np.cov(r,rowvar=False,ddof=1)*252;v=np.sqrt(np.maximum(np.diag(cov),1e-12))
    if mode=="fixed":return np.array([.75,.25])
    if mode=="equal":return np.array([.5,.5])
    if mode=="invvol":return np.array([1/v[0],1/v[1]])/sum(1/v)
    if mode=="risk75":
        # 75/25 Euler risk budgets, positive long-only; bisection.
        lo,hi=0.,1.
        for _ in range(60):
            z=(lo+hi)/2;w=np.array([z,1-z]);rc=w*(cov@w);share=rc[0]/max(rc.sum(),1e-12)
            if share>.75:hi=z
            else:lo=z
        return np.array([(lo+hi)/2,1-(lo+hi)/2])
    if mode=="minvar":
        den=cov[0,0]+cov[1,1]-2*cov[0,1]
        z=(cov[1,1]-cov[0,1])/den if den>1e-12 else .75
        return np.array([z,1-z])
    raise ValueError(mode)
def targets(x,d,mode,vt,lookback):
    n=len(d);r=x[1:]/x[:-1]-1;mo=d.to_period("M");last=np.r_[mo[1:]!=mo[:-1],True];monthly=np.r_[False,last[:-1]];annual=monthly&np.r_[False,d.month[:-1]==12]
    a=np.zeros((n,2));state=np.array([.75,.25]);exp=1.
    for i in range(n-1):
        event=i==0 or (last[i] if mode!="fixed_annual" or vt is not None else d[i].month==12 and last[i])
        if event:
            if i>=lookback:
                rr=r[i-lookback:i];state=weights(rr,"fixed" if mode.startswith("fixed") else mode)
                # Keep R35 50%-90% of risky capital except equal/inverse vol.
                if mode in ("risk75","minvar"):z=np.clip(state[0],.5,.9);state=np.array([z,1-z])
                if vt is not None:
                    vol=np.std(rr@state,ddof=1)*np.sqrt(252)
                    exp=min(1.,vt/max(vol,1e-8))
            else:state=np.array([.5,.5]) if mode=="equal" else np.array([.75,.25]);exp=1.
        a[i+1]=state*exp
    force=annual if mode=="fixed_annual" and vt is None else monthly
    return a,force
def ledger(x,cash,w,force,bp):
    # Fund-of-sleeves approximation: internal trades already paid; external
    # allocations incur cost on absolute sleeve flows, cash account no cost.
    r=x[1:]/x[:-1]-1;acct=np.zeros(2);ca=10000.;nav=[10000.];turn=fee=0.;alloc=[];orders=0
    for i in range(1,len(x)):
        acct*=1+r[i-1];ca*=1+cash[i];total=acct.sum()+ca
        if i==1 or force[i] or np.max(abs(w[i]-w[i-1]))>1e-12:
            post=total
            for _ in range(60):
                tr=np.abs(w[i]*post-acct).sum();new=total-bp/10000*tr
                if abs(post-new)<1e-9:post=new;break
                post=new
            tr=np.abs(w[i]*post-acct).sum();fee+=total-post;turn+=tr/total
            orders+=int((abs(w[i]*post-acct)>1e-7).sum());acct=w[i]*post;ca=post-acct.sum()
            assert ca>=-1e-8 and min(acct)>=-1e-8
        total=acct.sum()+ca;nav.append(total);alloc.append([*list(acct/total),ca/total])
    z=np.array(alloc)
    return np.array(nav),dict(mean_r35=float(z[:,0].mean()),mean_other=float(z[:,1].mean()),mean_cash=float(z[:,2].mean()),max_cash=float(z[:,2].max()),turnover=float(turn),fee=float(fee),orders=orders)
def tests():
    d=pd.bdate_range("2000-01-01",periods=400);x=np.exp(np.arange(400)[:,None]*np.array([.001,.002]));c=np.zeros(400)
    for mode,vt in (("fixed_annual",None),("risk75",None),("fixed",.15)):
        a,f=targets(x,d,mode,vt,63);y=x.copy();y[250:]*=10;b,_=targets(y,d,mode,vt,63)
        np.testing.assert_array_equal(a[:251],b[:251]);assert (a.sum(axis=1)<=1+1e-12).all()
        z,_=ledger(x,c,a,f,0);assert z[-1]>10000
    print("PASS target causality and long-only capital conservation")
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",required=True);p.add_argument("--out",required=True);a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True);tests()
    dates,names,px,spy,m,hashes=load(a.root);start=dates.get_loc(pd.Timestamp("2009-12-31"));d=dates[start:];cash,cm=cash_series(dates,out)
    old=pd.read_csv("lab19/results/nav.csv.gz",index_col=0,parse_dates=True);res=pd.read_csv("lab21/results/nav.csv.gz",index_col=0,parse_dates=True)
    for v in (old,res):assert np.array_equal(v.index.to_numpy(dtype="datetime64[ns]"),d.to_numpy(dtype="datetime64[ns]"))
    variants=[("fixed_annual",None,63),("fixed_monthly",None,63),("equal",None,63),("invvol",None,63),("risk75",None,63),("minvar",None,63),("fixed_monthly",.15,63),("fixed_monthly",.20,63),("risk75",.15,63),("risk75",.20,63),("risk75",None,126)]
    # Actual and joint gold/bond stress, plus missing-exit stress on actual.
    pairs=[("cash","SPY"),("cash","cash_assets_prior365"),("gold_vote","SPY"),("gold_vote","cash_assets_prior365"),("winner12_2","SPY"),("winner12_2","cash_assets_prior365"),("winner12_2","cash_assets_blend_prior365")]
    cases=[("actual","primary",10),("actual","cost30",30),("actual","unresolved_zero",10),("joint","cost30",30),("bear","cost30",30)]
    records=[];curves={};parity={}
    periods={"full":("2010","2025"),"pre2024":("2010","2023"),"early":("2010","2016"),"late":("2017","2025"),"2022":("2022","2022")}
    def mp(z):
        return {k:metric(z[l:r],spy[start+l:start+r],d[l:r]) for k,(lo,hi) in periods.items() for l,r in [(max(0,d.searchsorted(pd.Timestamp(lo+"-01-01"))-1),d.searchsorted(pd.Timestamp(hi+"-12-31"),side="right"))]}
    for gold,s in pairs:
      for path,sc,bp in cases:
        x=np.column_stack([res[path+"__R35__"+gold+"__"+sc],old[s+"__"+sc]])
        for mode,vt,lb in variants:
            w,force=targets(x,d,mode,vt,lb)
            z,st=ledger(x,cash[start:],w,force,bp);k=mode+("_v"+str(int(vt*100)) if vt else "")+("_126" if lb==126 else "")
            if mode=="fixed_annual":
                from pqm_signal_lab_slx17b import combine
                # Initial allocation incurs a real external cost; old combine does
                # not. Compare after removing initial fee by independent replay.
                # Annual transfer fee exact post-cost vs approximate old convention.
                _,ann=targets(x,d,mode,vt,lb);ref,_=combine(x[:,0],x[:,1],ann,bp)
                parity[gold+"_"+s+"_"+path+"_"+sc]=float(np.max(abs(z/ref-1)))
            records.append(dict(gold=gold,sleeve=s,path=path,scenario=sc,model=k,periods=mp(z),**st))
            curves[gold,s,path,sc,k]=z
    summaries=[]
    for gold,s in pairs:
      for k in sorted({r["model"] for r in records}):
        rr=[r for r in records if r["gold"]==gold and r["sleeve"]==s and r["model"]==k]
        a0=next(r for r in rr if r["path"]=="actual" and r["scenario"]=="primary");cost=[r["periods"]["full"] for r in rr if r["scenario"]=="cost30"]
        z=curves[gold,s,"actual","primary",k];ref=curves[gold,s,"actual","primary","fixed_annual"];rat=pd.Series(np.log(z/ref),index=d);m=rat.resample("ME").last()
        ci=next(x for x in bootstrap(m.diff().dropna()) if x["block"]==12)
        def roll(h):
            delta=(m-m.shift(h)).dropna()*12/h
            return dict(win=float((delta>1e-12).mean()),min=float(delta.min()),median=float(delta.median()))
        summaries.append(dict(gold=gold,sleeve=s,model=k,full=a0["periods"]["full"],pre=a0["periods"]["pre2024"]["cagr"],year2022=a0["periods"]["2022"]["cagr"],cash=a0["mean_cash"],r35=a0["mean_r35"],turn=a0["turnover"],min_cagr=min(r["cagr"] for r in cost),worst_dd=min(r["mdd"] for r in cost),min_calmar=min(r["calmar"] for r in cost),ci=ci,roll3=roll(36),roll5=roll(60)))
    result=dict(n=len(records),records=records,summary=summaries,old_combine_relative_diff=parity,limits=["Fund-of-sleeves approximation: underlying net NAV scaled; no exact order-level fund flows or tax. Initial capital transfer charged, unlike old annual combine; compare all arms with same fee contract. All risk estimates through prior close, execute next session close, 63-day warmup uses fixed 75/25 except equal. No leverage; monthly rebalance; risk75/minvar bounded 50-90% R35. Synthetic joint and bear reserve paths not historical joint returns. Seen sample. Vol target estimated from underlying returns, not guaranteed realized vol. No new identity or revenue coverage."])
    (out/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False));pd.DataFrame({"__".join(k):v for k,v in curves.items()},index=d).to_csv(out/"nav.csv.gz",compression="gzip")
    print("SLX22A_RESULT "+json.dumps(dict(n=result["n"],summary=summaries,max_old_diff=max(parity.values())),separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
