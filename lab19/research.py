"""SLX19: prior-observation identity sensitivity and single-factor coverage.
Read-only frozen SLX18 inputs. No SEC downloads, no cross-tag imputation.
"""
import argparse,json,gzip,re,math
from pathlib import Path
from datetime import date
from collections import Counter,defaultdict
import numpy as np,pandas as pd
from normalize import read,check,flow,require,F,P
from pqm_signal_lab_slx12 import read as source_read,cik,norm
from pqm_signal_lab_slx14a import finite,rank
from engine import run
C="cash_ttm_change"
def enrich(w,out):
    obs,oh=source_read("obs");sec,sh=source_read("sec")
    obs["date"]=pd.to_datetime(obs.as_of,errors="coerce");obs["cik0"]=obs.issuer_cik.map(cik);obs["norm"]=obs.ticker.map(norm)
    sec["cik0"]=sec.issuer_cik.map(cik)
    masters=sec.groupby("sec_id").cik0.agg(lambda x:set(x.dropna())).to_dict()
    # FIGI shape check prevents synthetic issuer identifiers masquerading as security IDs.
    o=obs[obs.status.eq("mapped")&obs.in_ticker_history.str.lower().eq("true")&obs.sec_id.str.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]")&obs.cik0.notna()].copy()
    o=o[o.apply(lambda r:masters.get(r.sec_id)=={r.cik0},axis=1)]
    by={k:v.sort_values("date") for k,v in o.groupby("norm")}
    old={(r["date"],r["ticker"]):r for r in read(w/"slx16b/identity_candidates.json")}
    rows=[];proof=[];valid=Counter();cash_errors=Counter()
    for i in range(8):
        f=w/"clean"/f"slx17a-{i}"/"panel.json";z=read(f)
        ev={(r["date"],r["ticker"]):r for r in read(w/f"slx17a-{i}"/"audit.json")}
        for r in z["rows"]:
            k=(r["date"],r["ticker"]);t=pd.Timestamp(r["date"]);base=re.sub(r"-\d{6}(?:_crsp)?$","",r["ticker"])
            # Selection uses observations strictly BEFORE anchor, not the old +/-92d window.
            # Candidate issuer agreement is a sensitivity check; master itself is retrospectively reconstructed.
            a=by.get(norm(base));r["prior_identity"]=False;r["prior_identity92"]=False
            if a is not None:
                a=a[(a.date<t)&(a.date>=t-pd.Timedelta(days=365))]
                if len(a):
                    last=a.date.max();latest=a[a.date==last];pairs=set(zip(latest.cik0,latest.sec_id))
                    recent=a[a.date>=t-pd.Timedelta(days=92)];chain=set(zip(a.cik0,a.sec_id))
                    if len(pairs)==1:
                        cc,figi=next(iter(pairs));agree=cc==r["cik"];stable=len(chain)==1
                        r["prior_identity"]=bool(agree and stable)
                        r["prior_identity92"]=bool(agree and stable and len(recent)>0)
                        proof.append(dict(date=r["date"],ticker=r["ticker"],candidate=r["cik"],prior_cik=cc,sec_id=figi,last=str(last.date()),age=int((t-last).days),n=len(a),stable=stable,agrees=agree,pin_cik=sorted(set(latest.pin_cik)),pin_sec_id=sorted(set(latest.pin_sec_id))))
                    else:valid["ambiguous_latest"]+=1
            # Revalidate stored TTM OCF improvement under same flow contract as profit/assets.
            value=r["change"].get(C)
            if value is not None:
                try:
                    e=ev[k];require(e["cik"]==r["cik"]);xs=e["evidence"][C]
                    a0,b,end=flow(xs[:-1],date.fromisoformat(r["date"]));s=xs[-1]
                    require(s["tag"]=="Assets" and s["end"]==xs[0]["end"] and s["accn"] and date.fromisoformat(s["end"])<=date.fromisoformat(s["filed"])<date.fromisoformat(r["date"]) and float(s["v"])>0)
                    require(math.isclose((a0-b)/float(s["v"]),value,abs_tol=1e-12,rel_tol=1e-12));valid["cash_assets"]+=1
                except (ValueError,TypeError,KeyError,ZeroDivisionError) as e:r["change"][C]=None;cash_errors[type(e).__name__]+=1
            rows.append(r)
        f.write_text(json.dumps(z,allow_nan=False))
    assert len(rows)==8503
    sums=[]
    for y in range(2009,2026):
        a=[r for r in rows if r["year"]==y]
        d=dict(year=y,n=len(a),prior365=sum(r["prior_identity"] for r in a),prior92=sum(r["prior_identity92"] for r in a),old_all_dates_before=sum(bool(old[r["date"],r["ticker"]].get("observed")) and max(old[r["date"],r["ticker"]]["observed"])<r["date"] for r in a))
        for k in (F,P,C):
            d[k]=sum(finite(r["change"][k]) for r in a);d[k+"_prior365"]=sum(r["prior_identity"] and finite(r["change"][k]) for r in a)
        sums.append(d)
    res=dict(coverage=sums,source_hashes=dict(obs=oh,sec=sh),source_rows=len(obs),figi_shape_rows=len(o),observation_range=[str(o.date.min()),str(o.date.max())],prior_proofs=len(proof),valid=dict(valid),cash_errors=dict(cash_errors),limits=["Prior dated observations only; retrospective mapping and security master, historical universe and synthetic suffix labels not independent PIT proof. No future event added to prior rule, but agreement with old candidate is a retrospective sensitivity filter. 365-day lookback and all same-pair observations required. FIGI shape is not authoritative certification. No cross-tag revenue additions."])
    (out/"identity.json").write_text(json.dumps(res,indent=2))
    (out/"identity_proofs.json.gz").write_bytes(gzip.compress(json.dumps(proof).encode(),mtime=0))
    return res

def selector(a,tier):
    out={"SPY":["SPY"],"raw_all":sorted([r["ticker"] for r in sorted(a,key=lambda r:(-r["mom"],r["ticker"]))[:20]])}
    stat={}
    for name,fac in (("margin",F),("profit",P),("cash_assets",C)):
        for gate in ("broad","prior365"):
            pool=[];seen=set()
            for r in sorted(a,key=lambda r:r["ticker"]):
                if not r["cik"] or r["cik"] in seen or not finite(r["change"][fac]) or (gate=="prior365" and not r["prior_identity"]):continue
                seen.add(r["cik"]);pool.append(r)
            on=len(pool)>=.6*len(a)
            stat[name+"_"+gate]=dict(n=len(pool),active=on)
            names=[name+"_"+gate,name+"_mom_"+gate,name+"_blend_"+gate]
            if not on:
                out.update({k:["SPY"] for k in names});continue
            q=rank(pool,lambda r:r["change"][fac]);m=rank(pool,lambda r:r["mom"])
            for k,s in zip(names,(q,m,{k:.75*m[k]+.25*q[k] for k in q})):
                out[k]=sorted(s,key=lambda k:(-s[k],k))[:20]
    # Engine expects raw_matched key; profit same coverage control, not an independent strategy.
    out["raw_matched"]=out["profit_mom_broad"]
    return out,stat

def main():
    p=argparse.ArgumentParser();p.add_argument("--work",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    w=Path(a.work);out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    ident=enrich(w,out)
    print("SLX19_ID "+json.dumps(ident,separators=(",",":")),flush=True)
    args=argparse.Namespace(panel=str(w/"clean"),root=str(w/"input"),bridge="evidence/sl02b_frozen_state_bridge.json",targets="evidence/sl03b2_frozen_target_bridge.json",out=str(out),tier="single_factor")
    result=run(args,selector)
    result["limits"]=["Independent per-factor 60% coverage, Top20 equally weighted, no price prefilter; paired momentum controls. 75% price +25% factor blend. Prior-observation identity sensitivity is not strict PIT certification. SLX18 cleaned F/P and revalidated cash/assets only; no cross-tag recovery. 2010-2025 all seen; SLX18 execution/cost/exit and R35 proxy conventions."]
    (out/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    compact=dict(coverage=[{k:v for k,v in r.items() if k!="picks"} for r in result["coverage"]],metrics=[dict(model=r["model"],scenario=r["scenario"],full=r["periods"]["full"],pre2024=r["periods"]["pre2024"]["cagr"],early=r["periods"]["early"]["cagr"],late=r["periods"]["late"]["cagr"],corr=r.get("monthly_corr")) for r in result["metrics"]],limits=result["limits"])
    print("SLX19_RESULT "+json.dumps(compact,separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
