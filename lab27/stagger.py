"""SLX27A: staggered annual cohorts, constant slot-count comparison.
Two phases x6 vs single12; four phases x6 vs single24 (new same-date24);
four phases x6 vs quarterly refreshed24. No financial inputs.
"""
import argparse,json,sys
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl04b3b4 import metric,bootstrap
from pqm_signal_lab_slx03c2 import cash_series
from pqm_signal_lab_slx16 import allocate_verified,tests
from pqm_signal_lab_slx17b import combine
sys.path.insert(0,str(Path("lab26").resolve()))
from phase import verified_events
from pqm_signal_lab_slx14a import rank
from residual import score
MODELS=("raw","dual_res","dr_skipmonth")
def targets(dates,names,px,spy,m):
    result={}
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
        sc={"raw":a,"dual_res":dr,"dr_skipmonth":{k:.75*dr[k]+.25*s[k] for k in a}}
        result[t]={k:sorted(a,key=lambda t:(-v[t],-dual[t],t))[:24] for k,v in sc.items()}
    return result
def pool(curves,force,bp):
    # independent sleeves; transfers charged only when rebalancing capital.
    x=np.asarray(curves).T;n=x.shape[1];a=np.ones(n)*10000/n;v=[10000.];fee=turn=0.
    for i in range(1,len(x)):
        a*=x[i]/x[i-1]
        if force[i]:
            total=a.sum();post=total
            for _ in range(60):
                tr=np.abs(post/n-a).sum();z=total-bp/10000*tr
                if abs(post-z)<1e-9:post=z;break
                post=z
            fee+=total-post;turn+=tr/total;a[:]=post/n
        v.append(float(a.sum()))
    return np.array(v),fee,turn
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",required=True);p.add_argument("--out",required=True);a=p.parse_args();tests();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    dates,names,px,spy,m,h=load(a.root);start=dates.get_loc(pd.Timestamp("2009-12-31"));d=dates[start:];cr,_=cash_series(dates,out)
    ix={k:i for i,k in enumerate(names)};picks=targets(dates,names,px,spy,m);events=verified_events(dates,start,names)
    monthly=np.r_[False,d.to_period("M")[1:]!=d.to_period("M")[:-1]];jan=monthly&np.r_[False,d.month[:-1]==12]
    phase={v:pd.read_csv(f"lab26/results/phase{v}/nav.csv.gz",index_col=0,parse_dates=True) for v in (3,6,9,12)}
    old=pd.read_csv("lab24/results/path_6/nav.csv.gz",index_col=0,parse_dates=True)
    for z in [*phase.values(),old]:assert np.array_equal(z.index.to_numpy(dtype="datetime64[ns]"),d.to_numpy(dtype="datetime64[ns]"))
    # Assert exact pick parity for all 6/12/20 prefixes across four phases.
    for v in phase:
        r=json.loads(Path(f"lab26/results/phase{v}/result.json").read_text())
        for row in r["coverage"]:
            t=pd.Timestamp(row["date"])
            for k in MODELS:
                for n in (6,12,20):assert picks[t][k][:n]==row["picks"][k+str(n)],(t,k,n)
    curves={};records=[];pairs=[];overlap=[]
    periods={"full":("2010","2025"),"common":("2011","2025"),"pre2024":("2011","2023"),"early":("2011","2016"),"late":("2017","2025")}
    def record(k,arm,sc,z,**st):
        mp={}
        for lab,(lo,hi) in periods.items():
            l=max(0,d.searchsorted(pd.Timestamp(lo+"-01-01"))-1);r=d.searchsorted(pd.Timestamp(hi+"-12-31"),side="right");mp[lab]=metric(z[l:r],spy[start+l:start+r],d[l:r])
        curves[k,arm,sc]=z;records.append(dict(model=k,arm=arm,scenario=sc,periods=mp,**st))
    for k in MODELS:
      for arm,months,n in (("single24",(12,),24),("quarterly24",(3,6,9,12),24),("single24_mar",(3,),24),("single24_jun",(6,),24),("single24_sep",(9,),24)):
        anchors={t:z[k][:n] for t,z in picks.items() if t.month in months and t<d[-1]};aa=sorted(anchors)
        cols=sorted({x for z in anchors.values() for x in z});u={x:i for i,x in enumerate(cols)};w=np.zeros((len(d),len(cols)));force=np.zeros(len(d),bool)
        for i in range(1,len(d)):
            t=d[i-1]
            if i==1 or t in anchors:
                state=anchors[max(t0 for t0 in aa if t0<=t)];force[i]=True
            w[i,[u[x] for x in state]]=1/n
        vv={}
        for i,t,v in events:
            if i>0 and t in u:vv.setdefault(i,[]).append((u[t],v))
        for sc,bp,rec in (("primary",10,1.),("cost30",30,1.),("unresolved_zero",10,0.)):
            z,st,_,_=allocate_verified(px[start:,[ix[x] for x in cols]],np.ones(len(d)),w,np.zeros(len(d)),force,monthly,bp,rec,cr[start:],verified=vv)
            record(k,arm,sc,z,**st)
      for sc,bp,_ in (("primary",10,1.),("cost30",30,1.),("unresolved_zero",10,0.)):
        for v in phase:
            for n in (6,12,20):record(k,f"single{n}_{v}",sc,phase[v][k+str(n)+"__"+sc].to_numpy())
        for arm,ms in (("stagger2_a",(6,12)),("stagger2_b",(3,9)),("stagger4",(3,6,9,12))):
            x=[phase[v][k+"6__"+sc].to_numpy() for v in ms]
            for suffix,f in (("",jan),("_drift",np.zeros(len(d),bool))):
                z,fee,turn=pool(x,f,bp);record(k,arm+suffix,sc,z,transfer_fee=fee,transfer_turnover=turn)
        for arm in ["stagger2_a","stagger2_b","stagger4","stagger4_drift","single24","single24_mar","single24_jun","single24_sep","quarterly24","single6_12","single12_12","single20_12"]:
            z,fee=combine(old["R35__"+sc].to_numpy(),curves[k,arm,sc],jan,bp);record(k,"mix_"+arm,sc,z,transfer_fee=fee)
      for t in sorted(picks):
        if t<pd.Timestamp("2010-12-31") or t>=d[-1]:continue
        for arm,ms in (("stagger2_a",(6,12)),("stagger2_b",(3,9)),("stagger4",(3,6,9,12))):
            basket=[picks[max(q for q in picks if q<=t and q.month==v)][k][:6] for v in ms];u=set(sum(basket,[]));weights=[sum(x in z for z in basket)/(6*len(ms)) for x in u]
            overlap.append(dict(model=k,date=str(t.date()),arm=arm,unique=len(u),effective=float(1/sum(x*x for x in weights)),max_weight=max(weights)))
    for k in MODELS:
      for arm,base in (("stagger2_a","single12_12"),("stagger2_b","single12_12"),("stagger4","single24"),("stagger4","quarterly24"),("stagger4_drift","stagger4"),("stagger4","single6_12"),("mix_stagger4","mix_single24"),("mix_stagger4","mix_single6_12"),("mix_stagger4","mix_quarterly24")):
        for sc in ("primary","cost30","unresolved_zero"):
            z=pd.Series(np.log(curves[k,arm,sc]/curves[k,base,sc]),index=d).loc["2010-12-31":];yr=z.diff().dropna().groupby(z.index[1:].year).sum()
            ci=next(v for v in bootstrap(z.resample("ME").last().diff().dropna()) if v["block"]==12) if sc=="primary" else None
            pairs.append(dict(model=k,arm=arm,base=base,scenario=sc,mean=float(yr.mean()),wins=int((yr>1e-12).sum()),no2=float(yr.sort_values().iloc[:-2].mean()),ci=[ci["lo"],ci["hi"]] if ci else None))
    result=dict(records=records,pairs=pairs,overlap=overlap,limits=["2011-25 common, all history seen. Staggered independent sleeves of six stocks each, equal initial capital, annual January capital rebalance or drift; duplicates permitted. Compare equal slot count not exact distinct security count; theoretical effective count based on target slots ignores NAV drift. Same-day24 four phases and quarterly refreshed24 are new controls, no lookahead selection of phase. Transfers approximate and gross, no netting, taxes absent. Historical prices and membership reconstructed. Six verified cash terms, other exits last mark/zero."])
    (out/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False));pd.DataFrame({"__".join(k):v for k,v in curves.items()},index=d).to_csv(out/"nav.csv.gz",compression="gzip")
    print("SLX27A_RESULT "+json.dumps(dict(n=len(records),metrics=[dict(model=r["model"],arm=r["arm"],scenario=r["scenario"],common=r["periods"]["common"]) for r in records],pairs=pairs,overlap=[dict(model=k,arm=arm,unique=float(np.mean([r["unique"] for r in overlap if r["model"]==k and r["arm"]==arm])),effective=float(np.mean([r["effective"] for r in overlap if r["model"]==k and r["arm"]==arm]))) for k in MODELS for arm in ("stagger2_a","stagger2_b","stagger4")]),separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
