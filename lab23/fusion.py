"""SLX23: fixed multifactor fusion, matched complete-case and missing-neutral controls.
Use sealed SLX19 cash/assets evidence and SLX22B market residual definition.
No parameter search; all data previously seen.
"""
import argparse,json,sys
from pathlib import Path
import numpy as np,pandas as pd
sys.path.insert(0,str(Path("lab21b").resolve()))
sys.path.insert(0,str(Path("lab22b").resolve()))
from industry import prepare
from residual import score
from pqm_signal_lab_slx14a import rank,finite
from pqm_signal_lab_sl04b3b4 import metric,bootstrap
from pqm_signal_lab_slx17b import combine
C="cash_ttm_change"
MODES=("raw","dual","raw_res","dual_res","dual_cash","fusion","vote")
def enrich(a,j,px,spy,ix):
    mr=np.diff(np.log(spy[j-504:j+1]))
    for r in a:
        p=px[j-504:j+1,ix[r["ticker"]]]
        r["mom6"]=float(p[-1]/p[-127]-1)
        if np.isfinite(p).all() and (p>0).all():
            z=np.diff(np.log(p));v=score(z[:252],z[252:],mr[:252,None],mr[252:,None])
            if v is not None:r["res"]=v
def choose(pool,n,gate,mode):
    m=rank(pool,lambda r:r["mom"]);s=rank(pool,lambda r:r["mom6"]);e=rank(pool,lambda r:r["res"])
    covered=[r for r in pool if r["prior_identity"] and finite(r["change"][C])]
    f=rank(covered,lambda r:r["change"][C]) if len(covered)>=2 else {}
    d={k:(m[k]+s[k])/2 for k in m}
    # When cash unavailable at individual stock level neutral score .5.
    # When year gate fails, redistribute missing cash weight to price score.
    q={k:f.get(k,.5) for k in m}
    scores={
        "raw":m,"dual":d,
        "raw_res":{k:.75*m[k]+.25*e[k] for k in m},
        "dual_res":{k:.75*d[k]+.25*e[k] for k in m},
        "dual_cash":{k:.75*d[k]+.25*q[k] if gate else d[k] for k in m},
        "fusion":{k:.75*d[k]+.125*e[k]+.125*q[k] if gate else .875*d[k]+.125*e[k] for k in m},
        # Vote at fixed top-quintile cutoff; double weight dual price vote;
        # tie-break on continuous dual price rank, never returns.
        "vote":{k:2*int(d[k]>=.8)+int(e[k]>=.8)+(int(q[k]>=.8) if gate else 0) for k in m}}
    out={k:sorted(m,key=lambda t:(-scores[k][t],-d[t],t))[:n] for k in MODES}
    if mode=="matched":
        assert gate and len(covered)==len(pool)
    corr={}
    if gate:
        z=pd.DataFrame({"m12":[m[r["ticker"]] for r in covered],"m6":[s[r["ticker"]] for r in covered],"res":[e[r["ticker"]] for r in covered],"cash":[q[r["ticker"]] for r in covered]})
        corr={a+"_"+b:float(z[a].corr(z[b])) for i,a in enumerate(z.columns) for b in z.columns[i+1:] if np.isfinite(z[a].corr(z[b]))}
    return out,corr
def selector(a,tier):
    mode,n=tier.split("_");n=int(n)
    pool=[r for r in a if "res" in r]
    # All concentration arms drawn from same full residual-eligible pool.
    # No price prefilter. Matched mode deduplicates issuer; all controls share pool.
    eligible=[];seen=set()
    for r in sorted(pool,key=lambda x:x["ticker"]):
        if r["prior_identity"] and finite(r["change"][C]) and r["cik"] not in seen:
            eligible.append(r);seen.add(r["cik"])
    gate=len(eligible)>=.6*len(a);base=pool if mode=="neutral" else eligible
    on=len(pool)>=.6*len(a) and (mode=="neutral" or gate)
    if not on:
        picks={k:["SPY"] for k in MODES};corr={}
    else:
        picks,corr=choose(base,n,gate,mode)
    # True marginal cash test: fusion with cash weight replaced by price,
    # keeping residual weight identical. If gate false fusion equals this arm.
    if on:
        m=rank(base,lambda r:r["mom"]);s=rank(base,lambda r:r["mom6"]);e=rank(base,lambda r:r["res"])
        d={k:(m[k]+s[k])/2 for k in m}
        picks["fusion_nocash"]=sorted(m,key=lambda t:(-(.875*d[t]+.125*e[t]),-d[t],t))[:n]
    else:picks["fusion_nocash"]=["SPY"]
    out={"SPY":["SPY"],**picks}
    assert all(len(v)==(1 if v==["SPY"] else n) for v in out.values())
    return out,dict(n=len(a),price=len(pool),cash=len(eligible),active=on,cash_on=bool(on and gate),corr=corr)
def tests():
    a=[dict(ticker=str(i),mom=i,mom6=i,res=i,prior_identity=False,change={C:None}) for i in range(30)]
    p,_=choose(a,6,False,"neutral");assert p["raw"]==p["dual"]==p["fusion"]==p["dual_cash"]
    # Score ranks monotonic; future data absent from selector.
    assert p["raw"]==["29","28","27","26","25","24"]
    print("PASS neutral fallback and fixed rank direction")
def main():
    sys.path.insert(0,str(Path("lab23").resolve()))
    from engine_adapter import run
    p=argparse.ArgumentParser();p.add_argument("--work",required=True);p.add_argument("--out",required=True);p.add_argument("--tier",required=True);a=p.parse_args();tests()
    w=Path(a.work);out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    count=prepare(w)
    args=argparse.Namespace(panel=str(w/"clean"),root=str(w/"input"),bridge="evidence/sl02b_frozen_state_bridge.json",targets="evidence/sl03b2_frozen_target_bridge.json",out=str(out),tier=a.tier)
    result=run(args,selector)
    nav=pd.read_csv(out/"nav.csv.gz",index_col=0,parse_dates=True);d=nav.index
    monthly=np.r_[False,d.to_period("M")[1:]!=d.to_period("M")[:-1]]
    annual=monthly&np.r_[False,d.month[:-1]==12]
    # Compare fused selection vs independent capital allocation of dual+res
    # and dual+cash, equal challenger capital. Same combined capital, but
    # different number of distinct securities; disclose overlap.
    def split(x,y,bp):
        a,b=5000.,5000.;v=[10000.];fee=0.
        for i in range(1,len(x)):
            a*=x[i]/x[i-1];b*=y[i]/y[i-1]
            if annual[i]:
                total=a+b;move=abs(b-.5*total);f=2*bp/10000*move
                a=b=.5*(total-f);fee+=f
            v.append(a+b)
        return np.array(v),fee
    periods={"full":("2010","2025"),"pre2024":("2010","2023"),"early":("2010","2016"),"late":("2017","2025")}
    spy=nav["SPY__primary"].to_numpy()
    for sc,bp in (("primary",10),("cost30",30),("unresolved_zero",10)):
        v,fee=split(nav["dual_res__"+sc].to_numpy(),nav["dual_cash__"+sc].to_numpy(),bp)
        u,fee2=combine(nav["R35__"+sc].to_numpy(),v,annual,bp)
        for k,z,f in (("separate",v,fee),("mix_separate",u,fee+fee2)):
            nav[k+"__"+sc]=z
            mp={}
            for lab,(lo,hi) in periods.items():
                l=max(0,d.searchsorted(pd.Timestamp(lo+"-01-01"))-1);r=d.searchsorted(pd.Timestamp(hi+"-12-31"),side="right")
                mp[lab]=metric(z[l:r],spy[l:r],d[l:r])
            # beta for new models uses net SPY sleeve NAV not price series;
            # do not report beta from these supplemental records.
            for q in mp.values():q.pop("beta",None)
            result["metrics"].append(dict(model=k,scenario=sc,periods=mp,transfer_fee=f))
    nav.to_csv(out/"nav.csv.gz",compression="gzip")
    pairs=[]
    for k,b in (("dual","raw"),("raw_res","raw"),("dual_res","dual"),("dual_cash","dual"),("fusion","dual"),("fusion","fusion_nocash"),("fusion","dual_res"),("vote","dual"),("separate","fusion"),("separate","dual")):
        for pre in ("","mix_"):
          for sc in ("primary","cost30","unresolved_zero"):
            a1=pre+k;b1=pre+b;z=np.log(nav[a1+"__"+sc]/nav[b1+"__"+sc]);yr=z.diff().dropna().groupby(z.index[1:].year).sum()
            active=[r["year"]+1 for r in result["coverage"] if r["year"]<=2024 and r["cash_on"]];v=yr.loc[active]
            ci=next(t for t in bootstrap(z.resample("ME").last().diff().dropna()) if t["block"]==12) if sc=="primary" else None
            pairs.append(dict(model=a1,base=b1,scenario=sc,log=float(yr.mean()),cash_active=len(v),cash_log=float(v.mean()) if len(v) else None,wins=int((yr>1e-12).sum()),losses=int((yr< -1e-12).sum()),ci=[ci["lo"],ci["hi"]] if ci else None))
    overlap=[]
    for r in result["coverage"]:
        if r["year"]>2024:continue
        a0=set(r["picks"]["dual_res"]);b0=set(r["picks"]["dual_cash"]);f=set(r["picks"]["fusion"])
        overlap.append(dict(year=r["year"],cash_on=r["cash_on"],separate_names=len(a0|b0),fusion_names=len(f),overlap=len(a0&b0),fusion_dual_overlap=len(f&set(r["picks"]["dual"]))))
    result.update(count=count,matched=pairs,overlap=overlap,limits=["All 2010-25 seen. Full residual-eligible price universe, no Top30 prefilter, so 6/12/20 vary only concentration. Neutral mode uses .5 for missing cash and 60% coverage gate measured after issuer dedup; neutral price pool not issuer-deduplicated, possible duplicate share classes. Matched mode deduplicates issuer and all arms fall back SPY when gate fails. Fixed dual score average 6m/12m ranks, 75/25 or 75/12.5/12.5; vote uses top quintile and dual tie-break. Separate challenger holds two independent sub-sleeves, potentially more distinct names than fusion. SLX19 prior-date sensitivity not PIT certification. Same R35 proxy, verified six exits, other exits last-mark or zero. Supplemental separate metrics use net SPY proxy for beta (omitted). No independent OOS."])
    (out/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX23_RESULT "+json.dumps(dict(tier=a.tier,count=count,coverage=[{k:v for k,v in r.items() if k!="picks"} for r in result["coverage"]],metrics=[dict(model=r["model"],scenario=r["scenario"],full=r["periods"]["full"],pre=r["periods"]["pre2024"]["cagr"],early=r["periods"]["early"]["cagr"],late=r["periods"]["late"]["cagr"],missing=r.get("missing_events")) for r in result["metrics"]],pairs=pairs,overlap=overlap),separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
