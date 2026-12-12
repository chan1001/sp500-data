"""SLX22B disjoint beta estimation, market and historical SIC peer residual.
Peer set is formation-date eligible membership with prior SIC and identity sensitivity,
NOT daily historical sector index; excludes own CIK; no future return inputs.
"""
import argparse,json,gzip
from pathlib import Path
from collections import defaultdict
import numpy as np,pandas as pd
from pqm_signal_lab_slx14a import rank
from pqm_signal_lab_sl04b3b4 import bootstrap
from normalize import read
def score(train,test,ftrain,ftest):
    f=ftrain-ftrain.mean(axis=0)
    if np.linalg.matrix_rank(f)<f.shape[1]:return None
    b=np.linalg.lstsq(f,train-train.mean(),rcond=None)[0]
    e=test-ftest@b
    vol=np.std(e,ddof=1)
    if not np.isfinite(vol) or vol<1e-9:return None
    return float(e.sum()/vol/np.sqrt(len(e)))
def enrich(a,j,px,spy,ix):
    assert j>=504
    # Disjoint train and test intervals share only one boundary price.
    mr=np.diff(np.log(spy[j-504:j+1]));mt=mr[:252,None];ms=mr[252:,None]
    groups=defaultdict(list);seen=set();allr={}
    for r in sorted(a,key=lambda r:r["ticker"]):
        p=px[j-504:j+1,ix[r["ticker"]]]
        if not np.isfinite(p).all() or not (p>0).all():continue
        z=np.diff(np.log(p));s=score(z[:252],z[252:],mt,ms)
        if s is None:continue
        r["market_residual"]=s;allr[r["ticker"]]=z
        if not r.get("prior_identity") or not r.get("sic_record") or r["cik"] in seen:continue
        seen.add(r["cik"]);assert r["sic_record"][0]<r["date"].replace("-","")
        groups[r["sic_record"][1][:2]].append(r)
    for g in groups.values():
        if len(g)<5:continue
        z=np.stack([allr[r["ticker"]] for r in g]);total=z.sum(axis=0)
        for i,r in enumerate(g):
            peer=(total-z[i])/(len(g)-1)
            f=np.column_stack([mr,peer])
            s=score(z[i,:252],z[i,252:],f[:252],f[252:])
            if s is not None:r["industry_residual"]=s
def selector(a,tier):
    out={"SPY":["SPY"]};stats={}
    for label,key in (("market","market_residual"),("industry","industry_residual")):
        pool=[r for r in a if key in r];on=len(pool)>=.6*len(a)
        stats[label]=dict(n=len(pool),active=on)
        names=["raw20","resid20","blend20","raw6","resid6","blend6"]
        if label=="industry":names+=["market20","market6"]
        if not on:
            out.update({label+"_"+k:["SPY"] for k in names});continue
        raw=sorted(pool,key=lambda r:(-r["mom"],r["ticker"]));top=raw[:30]
        def select(g,n,small):
            m=rank(g,lambda r:r["mom"]);q=rank(g,lambda r:r[key])
            s={"raw":m,"resid":q,"blend":{k:.75*m[k]+.25*q[k] for k in m}}
            if label=="industry":s["market"]=rank(g,lambda r:r["market_residual"])
            for k,v in s.items():out[label+"_"+k+str(n)]=sorted(v,key=lambda t:(-v[t],t))[:n]
        select(raw,20,False);select(top,6,True)
    out["raw_matched"]=out["market_raw20"]
    return out,stats
def tests():
    rng=np.random.default_rng(42);f=rng.normal(0,.01,(504,2));noise=rng.normal(0,.003,504);z=f@np.array([1.2,.7])+noise
    s=score(z[:252],z[252:],f[:252],f[252:])
    # Adding known market/industry exposures does not change residual score.
    y=z+f@np.array([2.,-3.]);np.testing.assert_allclose(s,score(y[:252],y[252:],f[:252],f[252:]),atol=1e-10)
    print("PASS disjoint residual exposure invariance")
def main():
    from engine_adapter import run
    p=argparse.ArgumentParser();p.add_argument("--work",required=True);p.add_argument("--out",required=True);a=p.parse_args();tests()
    w=Path(a.work);out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    proof=json.loads(gzip.decompress(Path("lab19/results/identity_proofs.json.gz").read_bytes()))
    pp={(r["date"],r["ticker"]):r["prior_cik"] for r in proof if r["stable"] and r["agrees"]};assert len(pp)==6696
    n=0
    for i in range(8):
        f=w/"clean"/f"slx17a-{i}"/"panel.json";z=read(f)
        for r in z["rows"]:
            r["prior_identity"]=pp.get((r["date"],r["ticker"]))==r["cik"] and bool(r["cik"]);n+=r["prior_identity"]
        f.write_text(json.dumps(z,allow_nan=False))
    assert n==6696
    args=argparse.Namespace(panel=str(w/"clean"),root=str(w/"input"),bridge="evidence/sl02b_frozen_state_bridge.json",targets="evidence/sl03b2_frozen_target_bridge.json",out=str(out),tier="residual")
    result=run(args,selector)
    nav=pd.read_csv(out/"nav.csv.gz",index_col=0,parse_dates=True);pairs=[]
    for lab in ("market","industry"):
      active=[r["year"]+1 for r in result["coverage"] if r["year"]<=2024 and r[lab]["active"]]
      for n in (6,20):
       for k in ("resid","blend"):
        for base in (["raw","market"] if lab=="industry" else ["raw"]):
         for pre in ("","mix_"):
          for sc in ("primary","cost30","unresolved_zero"):
            m=pre+lab+"_"+k+str(n);b=pre+lab+"_"+base+str(n)
            z=np.log(nav[m+"__"+sc]/nav[b+"__"+sc]);yr=z.diff().dropna().groupby(z.index[1:].year).sum();v=yr.loc[active]
            ci=next(x for x in bootstrap(z.resample("ME").last().diff().dropna()) if x["block"]==12)
            pairs.append(dict(model=m,base=b,scenario=sc,active=len(active),active_log=float(v.mean()) if len(v) else None,wins=int((v>1e-12).sum()),losses=int((v< -1e-12).sum()),ci=[ci["lo"],ci["hi"]]))
    result.update(matched=pairs,limits=["2010-25 all seen. 252-session training then 252-session scoring with beta fixed; no intercept subtraction, standardized abnormal cumulative log return. Market model previously studied; industry factor new, equal-weight leave-one-issuer-out returns of formation-date historical SIC peers, not a contemporaneous investable sector index. Retrospective identity sensitivity, group >=5, 60% eligibility gate; SPY fallback. Six-name arms within Top30 by raw 12m; twenty-name arms global; matched pool controls. No exact R35 individual stops or RSI70. Costs and exit settlement inherited."])
    (out/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX22B_RESULT "+json.dumps(dict(coverage=[dict(year=r["year"],market=r["market"],industry=r["industry"]) for r in result["coverage"]],metrics=[dict(model=r["model"],scenario=r["scenario"],full=r["periods"]["full"],pre=r["periods"]["pre2024"]["cagr"]) for r in result["metrics"]],pairs=pairs),separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
