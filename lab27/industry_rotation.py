"""SLX27B: historical filing SIC industry rotation, same pool controls.
No current sector labels, no financial predictors. Annual SIC coverage gate.
"""
import argparse,json,gzip
from pathlib import Path
from collections import defaultdict
import numpy as np,pandas as pd
from pqm_signal_lab_slx14a import rank
from pqm_signal_lab_sl04b3b4 import bootstrap
from normalize import read
from engine import run
def selector(a,tier):
    groups=defaultdict(list);seen=set()
    for r in sorted(a,key=lambda x:x["ticker"]):
        if not r.get("sic_record") or not r["cik"] or r["cik"] in seen or (tier=="prior365" and not r["prior_identity"]):continue
        assert r["sic_record"][0]<r["date"].replace("-","")
        seen.add(r["cik"]);groups[r["sic_record"][1][:2]].append(r)
    groups={k:g for k,g in groups.items() if len(g)>=5};pool=sum(groups.values(),[])
    on=len(pool)>=.6*len(a)
    keys=("raw12","raw20","blend12","blend20","relative12","relative20","rotation12","rotation20","diverse12","diverse20","weak12","weak20")
    out={"SPY":["SPY"]}
    if not on:
        out.update({k:["SPY"] for k in keys});return out,dict(n=len(pool),groups=len(groups),active=on)
    # Equal-weight trailing log return of formation-date group constituents;
    # NOT a tradable sector index or historical daily group membership.
    ig={k:float(np.mean([np.log1p(r["mom"]) for r in g])) for k,g in groups.items()}
    group_order=sorted(groups,key=lambda k:(-ig[k],k));q=rank([{"ticker":k,"v":v} for k,v in ig.items()],lambda r:r["v"])
    m=rank(pool,lambda r:r["mom"]);within={};gmap={}
    for k,g in groups.items():
        within.update(rank(g,lambda r:r["mom"]));gmap.update({r["ticker"]:k for r in g})
    blend={k:.75*m[k]+.25*q[gmap[k]] for k in m}
    rel={k:.75*m[k]+.25*within[k] for k in m}
    for n in (12,20):
        for k,z in (("raw",m),("blend",blend),("relative",rel)):
            out[k+str(n)]=sorted(z,key=lambda t:(-z[t],t))[:n]
        # strong vs weak industry rotation: exactly 4 industries, 3 or 5 stocks each.
        for k,order in (("rotation",group_order),("weak",group_order[::-1])):
            out[k+str(n)]=[r["ticker"] for sic in order[:4] for r in sorted(groups[sic],key=lambda r:(-r["mom"],r["ticker"]))[:n//4]]
        # Same 4-group slot structure, chosen by highest single stock momentum
        # rather than group momentum; distinguishes concentration from group selection.
        order=sorted(groups,key=lambda k:(-max(r["mom"] for r in groups[k]),k))
        out["diverse"+str(n)]=[r["ticker"] for sic in order[:4] for r in sorted(groups[sic],key=lambda r:(-r["mom"],r["ticker"]))[:n//4]]
    assert all(len(v)==int(k[-2:]) for k,v in out.items() if k!="SPY")
    out["raw_matched"]=out["raw20"]
    return out,dict(n=len(pool),groups=len(groups),active=on,industry_order=group_order,industry_returns=ig)
def wrap(a,tier):
    out,stat=selector(a,tier)
    out["raw_matched"]=out["raw20"]
    return out,stat
def main():
    p=argparse.ArgumentParser();p.add_argument("--work",required=True);p.add_argument("--out",required=True);p.add_argument("--tier",required=True);a=p.parse_args();w=Path(a.work);out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    proof=json.loads(gzip.decompress(Path("lab19/results/identity_proofs.json.gz").read_bytes()));pp={(r["date"],r["ticker"]):r["prior_cik"] for r in proof if r["stable"] and r["agrees"]};assert len(pp)==6696
    n=0
    for i in range(8):
        f=w/"clean"/f"slx17a-{i}"/"panel.json";z=read(f)
        for r in z["rows"]:
            r["prior_identity"]=bool(r["cik"]) and pp.get((r["date"],r["ticker"]))==r["cik"];n+=r["prior_identity"]
        f.write_text(json.dumps(z,allow_nan=False))
    assert n==6696
    args=argparse.Namespace(panel=str(w/"clean"),root=str(w/"input"),bridge="evidence/sl02b_frozen_state_bridge.json",targets="evidence/sl03b2_frozen_target_bridge.json",out=str(out),tier=a.tier)
    result=run(args,wrap);nav=pd.read_csv(out/"nav.csv.gz",index_col=0,parse_dates=True);pairs=[]
    active=[r["year"]+1 for r in result["coverage"] if r["year"]<=2024 and r["active"]]
    for n in (12,20):
      for k,b in (("blend","raw"),("relative","raw"),("rotation","raw"),("rotation","diverse"),("rotation","weak"),("diverse","raw")):
       for pre in ("","mix_"):
        for sc in ("primary","cost30","unresolved_zero"):
            x=pre+k+str(n);y=pre+b+str(n);z=np.log(nav[x+"__"+sc]/nav[y+"__"+sc]);yr=z.diff().dropna().groupby(z.index[1:].year).sum();v=yr.loc[active]
            ci=next(q for q in bootstrap(z.resample("ME").last().diff().dropna()) if q["block"]==12) if sc=="primary" else None
            pairs.append(dict(model=x,base=y,scenario=sc,active=len(active),active_log=float(v.mean()) if len(v) else None,wins=int((v>1e-12).sum()),no2=float(v.sort_values().iloc[:-2].mean()) if len(v)>2 else None,ci=[ci["lo"],ci["hi"]] if ci else None))
    result.update(matched=pairs,limits=["SIC two-digit historical filing proxy, retrospectively mapped issuer identity; strict prior observation sensitivity not certified PIT. Group >=5; one CIK per issuer. Coverage gate 60%, all arms SPY fallback. Group score mean trailing log return of formation-date members, not contemporaneous daily sector index. Rotation 4 strongest SIC groups, 3 or 5 equal-weight stocks each, weak-group negative control, concentration-matched diverse control. Annual only; seen sample. Same R35 proxy and 6 verified exit events, other exits last mark/zero."])
    (out/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX27B_RESULT "+json.dumps(dict(tier=a.tier,n=len(result["metrics"]),coverage=[dict(year=r["year"],n=r["n"],groups=r["groups"],active=r["active"]) for r in result["coverage"]],metrics=[dict(model=r["model"],scenario=r["scenario"],full=r["periods"]["full"],pre=r["periods"]["pre2024"]["cagr"]) for r in result["metrics"]],pairs=pairs),separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
