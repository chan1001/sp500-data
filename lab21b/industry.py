"""SLX21B industry-relative cash flow and quota-matched controls.
Use sealed prior-observation proof and validated historical filing SIC, no external requests.
"""
import argparse,json,gzip,math
from pathlib import Path
from datetime import date
from collections import defaultdict,Counter
import pandas as pd,numpy as np
from normalize import read,flow,require
from engine import run
from pqm_signal_lab_slx14a import finite,rank
from pqm_signal_lab_sl04b3b4 import bootstrap
C="cash_ttm_change"
def prepare(w):
    proof=read_gz(Path("lab19/results/identity_proofs.json.gz"))
    pp={(r["date"],r["ticker"]):r["prior_cik"] for r in proof if r["stable"] and r["agrees"]}
    assert len(pp)==6696
    count=Counter()
    for i in range(8):
        f=w/"clean"/f"slx17a-{i}"/"panel.json";z=read(f)
        ev={(r["date"],r["ticker"]):r for r in read(w/f"slx17a-{i}"/"audit.json")}
        for r in z["rows"]:
            k=(r["date"],r["ticker"]);r["prior_identity"]=k in pp and pp[k]==r["cik"]
            count["prior"]+=r["prior_identity"]
            v=r["change"].get(C)
            if v is not None:
                try:
                    e=ev[k];require(e["cik"]==r["cik"]);xs=e["evidence"][C];cut=date.fromisoformat(r["date"])
                    a,b,end=flow(xs[:-1],cut);s=xs[-1]
                    require(s["tag"]=="Assets" and s["end"]==xs[0]["end"] and s["accn"] and date.fromisoformat(s["end"])<=date.fromisoformat(s["filed"])<cut and float(s["v"])>0)
                    require(math.isclose((a-b)/float(s["v"]),v,abs_tol=1e-12,rel_tol=1e-12))
                    count["cash_valid"]+=1
                except (ValueError,TypeError,KeyError,ZeroDivisionError):r["change"][C]=None;count["cash_reject"]+=1
        f.write_text(json.dumps(z,allow_nan=False))
    assert count["prior"]==6696
    return dict(count)
def read_gz(p):return json.loads(gzip.decompress(p.read_bytes()))
def quota(groups,n=20):
    # Largest remainder in proportion to eligible issuer pool, stable SIC tie-break.
    size=sum(len(g) for g in groups.values());ideal={k:n*len(g)/size for k,g in groups.items()}
    q={k:math.floor(v) for k,v in ideal.items()}
    for k in sorted(q,key=lambda k:(-(ideal[k]-q[k]),k))[:n-sum(q.values())]:q[k]+=1
    assert sum(q.values())==n and all(q[k]<=len(groups[k]) for k in q)
    return q
def selector(a,tier):
    out={"SPY":["SPY"]};stat={}
    for label in ("broad","prior365"):
        seen=set();groups=defaultdict(list)
        for r in sorted(a,key=lambda r:r["ticker"]):
            if not r["cik"] or r["cik"] in seen or not finite(r["change"][C]) or (label=="prior365" and not r["prior_identity"]) or not r.get("sic_record"):continue
            s=r["sic_record"];assert s[0]<r["date"].replace("-","")
            seen.add(r["cik"]);groups[s[1][:2]].append(r)
        groups={k:g for k,g in groups.items() if len(g)>=5};pool=sum(groups.values(),[])
        on=len(pool)>=.6*len(a)
        stat[label]=dict(n=len(pool),active=on,groups=len(groups))
        keys=["global_mom","global_cash","global_blend","relative_cash","relative_blend","quota_mom","quota_cash","quota_blend"]
        if not on:
            out.update({label+"_"+k:["SPY"] for k in keys});continue
        m=rank(pool,lambda r:r["mom"]);q=rank(pool,lambda r:r["change"][C])
        mr={};qr={}
        for g in groups.values():
            mr.update(rank(g,lambda r:r["mom"]));qr.update(rank(g,lambda r:r["change"][C]))
        sc={"global_mom":m,"global_cash":q,"global_blend":{k:.75*m[k]+.25*q[k] for k in m},"relative_cash":qr,"relative_blend":{k:.75*mr[k]+.25*qr[k] for k in mr}}
        for k,v in sc.items():out[label+"_"+k]=sorted(v,key=lambda t:(-v[t],t))[:20]
        alloc=quota(groups)
        stat[label]["quotas"]=alloc
        for k,v in (("quota_mom",mr),("quota_cash",qr),("quota_blend",{k:.75*mr[k]+.25*qr[k] for k in mr})):
            z=[]
            for sic,g in sorted(groups.items()):
                z+=sorted([r["ticker"] for r in g],key=lambda t:(-v[t],t))[:alloc[sic]]
            assert len(z)==20 and len(set(z))==20
            out[label+"_"+k]=z
    out["raw_matched"]=out["broad_global_mom"]
    return out,stat
def main():
    p=argparse.ArgumentParser();p.add_argument("--work",required=True);p.add_argument("--out",required=True);a=p.parse_args();w=Path(a.work);out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    count=prepare(w);args=argparse.Namespace(panel=str(w/"clean"),root=str(w/"input"),bridge="evidence/sl02b_frozen_state_bridge.json",targets="evidence/sl03b2_frozen_target_bridge.json",out=str(out),tier="sic_cash")
    result=run(args,selector)
    nav=pd.read_csv(out/"nav.csv.gz",index_col=0,parse_dates=True)
    paired=[]
    for tier in ("broad","prior365"):
        active=[r["year"]+1 for r in result["coverage"] if r["year"]<=2024 and r[tier]["active"]]
        for mode,base in (("global_cash","global_mom"),("global_blend","global_mom"),("relative_cash","global_cash"),("relative_blend","global_blend"),("quota_cash","quota_mom"),("quota_blend","quota_mom"),("quota_cash","global_cash"),("quota_blend","global_blend")):
            for prefix in ("","mix_"):
                for scenario in ("primary","cost30","unresolved_zero"):
                    name=prefix+tier+"_"+mode;ctrl=prefix+tier+"_"+base
                    ratio=np.log(nav[name+"__"+scenario]/nav[ctrl+"__"+scenario])
                    yr=ratio.diff().dropna().groupby(ratio.index[1:].year).sum();v=yr.loc[active]
                    ci=next(x for x in bootstrap(ratio.resample("ME").last().diff().dropna()) if x["block"]==12)
                    paired.append(dict(name=name,control=ctrl,scenario=scenario,active=len(active),annual_log=float(yr.mean()),active_log=float(v.mean()) if len(v) else None,wins=int((v>1e-12).sum()),losses=int((v< -1e-12).sum()),ci=[ci["lo"],ci["hi"]]))
    result.update(count=count,matched=paired,limits=["SLX19 prior-observation sensitivity not independently certified PIT. Same cleaned cash/assets, historical filing SIC 2-digit proxy; groups >=5. 60% eligible universe gate after SIC and issuer dedup, otherwise SPY fallback. Relative score alone not industry-neutral; quota strategies identical annual group counts and initial group weights, drift thereafter. All samples seen; no new financial or identity data. R35 proxy, independent 75/25 capital, costs and exits as SLX19."])
    (out/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX21B_RESULT "+json.dumps(dict(count=count,coverage=[dict(year=r["year"],broad=r["broad"],prior365=r["prior365"]) for r in result["coverage"]],metrics=[dict(model=r["model"],scenario=r["scenario"],full=r["periods"]["full"],pre2024=r["periods"]["pre2024"]["cagr"]) for r in result["metrics"]],matched=paired),separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
