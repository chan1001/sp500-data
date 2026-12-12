"""SLX26A: annual formation month robustness, no new financial data.
Same daily execution convention, equal-weight selections, four calendar phases.
"""
import argparse,json,sys
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl04b3b4 import metric,bootstrap
from pqm_signal_lab_slx03c2 import cash_series
from pqm_signal_lab_slx16 import allocate_verified,tests
from pqm_signal_lab_slx17b import combine
from pqm_signal_lab_slx14a import rank
sys.path.insert(0,str(Path("lab22b").resolve()))
from residual import score
def select(dates,names,px,spy,m):
    result={};coverage=[]
    for t,g in m.groupby("date"):
        t=pd.Timestamp(t)
        if t<pd.Timestamp("2009-01-01") or t.month not in (3,6,9,12):continue
        j=dates.get_loc(t);ids=g.col_id.to_numpy(int);p=px[j-504:j+1,ids];ok=np.isfinite(p).all(axis=0)&(p>0).all(axis=0);ids=ids[ok];p=p[:,ok]
        r=[];mr=np.diff(np.log(spy[j-504:j+1]))
        for k,i in enumerate(ids):
            z=p[:,k];lr=np.diff(np.log(z));e=score(lr[:252],lr[252:],mr[:252,None],mr[252:,None])
            if e is not None:r.append(dict(ticker=names[i],mom=float(z[-1]/z[-253]-1),mom6=float(z[-1]/z[-127]-1),res=e,skip=float(np.log(z[-22]/z[-253]))))
        assert len(r)>=.6*len(g)
        a,b,e,s=[rank(r,lambda r:r[k]) for k in ("mom","mom6","res","skip")]
        dual={k:(a[k]+b[k])/2 for k in a};dr={k:.75*dual[k]+.25*e[k] for k in a}
        sc={"raw":a,"dual":dual,"raw_res":{k:.75*a[k]+.25*e[k] for k in a},"dual_res":dr,"dr_skipmonth":{k:.75*dr[k]+.25*s[k] for k in a},"skipmonth":s,"price_vote":{k:2*int(dual[k]>=.8)+int(e[k]>=.8) for k in a}}
        picks={f"{k}{n}":[x for x in sorted(a,key=lambda t:(-v[t],-dual[t],t))[:n]] for k,v in sc.items() for n in (6,12,20)}
        result[t]=picks;coverage.append(dict(date=str(t.date()),n=len(g),eligible=len(r),picks=picks))
    return result,coverage
def verified_events(dates,start,names):
    audit=json.loads(Path("evidence/slx15d_exit_audit_20261212.json").read_text())["result"]["rows"]
    terms=json.loads(Path("evidence/slx15d_primary_cash_terms_20261212.json").read_text())["cases"]
    return [(dates.get_loc(pd.Timestamp(e["gap"]))-start,x["ticker"],x["cash"]/x["raw_close"]) for x in terms for e in audit if e["ticker"]==x["ticker"] and e["last"]==x["last"] and x["ticker"] in names]
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",required=True);p.add_argument("--out",required=True);p.add_argument("--phase",type=int,required=True);a=p.parse_args();tests();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    dates,names,px,spy,m,h=load(a.root);start=dates.get_loc(pd.Timestamp("2009-12-31"));d=dates[start:];cr,_=cash_series(dates,out)
    ix={k:i for i,k in enumerate(names)};picks,cov=select(dates,names,px,spy,m)
    phase={t:z for t,z in picks.items() if t.month==a.phase}
    old=pd.read_csv("lab24/results/path_6/nav.csv.gz",index_col=0,parse_dates=True)
    assert np.array_equal(old.index.to_numpy(dtype="datetime64[ns]"),d.to_numpy(dtype="datetime64[ns]"))
    gold=np.ones(len(d));zero=np.zeros(len(d));monthly=np.r_[False,d.to_period("M")[1:]!=d.to_period("M")[:-1]]
    jan=monthly&np.r_[False,d.month[:-1]==12]
    annual=monthly&np.r_[False,d.month[:-1]==a.phase]
    events=verified_events(dates,start,names)
    keys=list(next(iter(phase.values())));curves={};rec=[];pairs=[];parity={}
    periods={"full":("2010","2025"),"common":("2011","2025"),"early":("2011","2016"),"late":("2017","2025"),"pre2024":("2011","2023")}
    def record(k,sc,z,st):
        q={}
        for lab,(lo,hi) in periods.items():
            l=max(0,d.searchsorted(pd.Timestamp(lo+"-01-01"))-1);r=d.searchsorted(pd.Timestamp(hi+"-12-31"),side="right")
            q[lab]=metric(z[l:r],spy[start+l:start+r],d[l:r])
        curves[k,sc]=z;rec.append(dict(model=k,scenario=sc,periods=q,**st))
    anchors=sorted(phase)
    for k in keys:
        cols=sorted({x for t,z in phase.items() if t<d[-1] for x in z[k]});u={x:i for i,x in enumerate(cols)}
        w=np.zeros((len(d),len(cols)));state=None
        for i in range(1,len(d)):
            t=d[i-1]
            if i==1 or t in phase:
                at=max(x for x in anchors if x<=t);state=phase[at][k]
            w[i,[u[x] for x in state]]=1/len(state)
        vv={}
        for i,t,v in events:
            if i>0 and t in u:vv.setdefault(i,[]).append((u[t],v))
        for sc,bp,recovery in (("primary",10,1.),("cost30",30,1.),("unresolved_zero",10,0.)):
            z,st,_,_=allocate_verified(px[start:,[ix[x] for x in cols]],gold,w,zero,annual,monthly,bp,recovery,cr[start:],verified=vv)
            record(k,sc,z,st)
            v,fee=combine(old["R35__"+sc].to_numpy(),z,jan,bp);record("mix_"+k,sc,v,dict(transfer_fee=fee))
            if a.phase==12 and k in ("raw6","dual_res6","dr_skipmonth6","skipmonth6"):
                ref=old[k[:-1]+"__"+sc].to_numpy();np.testing.assert_allclose(z,ref,rtol=1e-12,atol=1e-7);parity[k+"_"+sc]=float(abs(z-ref).max())
        print("SLX26A_MODEL",a.phase,k,flush=True)
    for n in (6,12,20):
        for k,b in (("dual","raw"),("raw_res","raw"),("dual_res","raw"),("dual_res","dual"),("dr_skipmonth","dual_res"),("dr_skipmonth","raw"),("skipmonth","raw"),("price_vote","raw"),("price_vote","dual_res")):
            for pre in ("","mix_"):
                for sc in ("primary","cost30","unresolved_zero"):
                    k0=pre+k+str(n);b0=pre+b+str(n);z=pd.Series(np.log(curves[k0,sc]/curves[b0,sc]),index=d);yr=z.diff().dropna().groupby(d[1:].year).sum().loc[2011:]
                    ci=next(v for v in bootstrap(z.loc["2010-12-31":].resample("ME").last().diff().dropna()) if v["block"]==12) if sc=="primary" else None
                    pairs.append(dict(model=k0,base=b0,scenario=sc,mean=float(yr.mean()),wins=int((yr>1e-12).sum()),no2=float(yr.sort_values().iloc[:-2].mean()),early=float(yr.loc[:2016].mean()),late=float(yr.loc[2017:].mean()),ci=[ci["lo"],ci["hi"]] if ci else None))
    res=dict(phase=a.phase,coverage=[r for r in cov if pd.Timestamp(r["date"]).month==a.phase],metrics=rec,pairs=pairs,parity=parity,limits=["Common 2011-25 evaluation, initial partial cohort from last prior formation at start 2010, no choice of optimal phase; overlapping samples. All price-only, vote excludes cash due to annual-only financial panel. Annual formation and next close execution; fixed January external sleeve rebalancing. R35 frozen research proxy. Six verified cash terms only; unverified last mark or zero. All history seen."])
    (out/"result.json").write_text(json.dumps(res,indent=2,allow_nan=False));pd.DataFrame({"__".join(k):v for k,v in curves.items()},index=d).to_csv(out/"nav.csv.gz",compression="gzip")
    print("SLX26A_RESULT "+json.dumps(dict(phase=a.phase,parity=parity,metrics=[dict(model=r["model"],scenario=r["scenario"],common=r["periods"]["common"],full=r["periods"]["full"]) for r in rec],pairs=pairs),separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
