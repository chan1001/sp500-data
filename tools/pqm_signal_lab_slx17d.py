"""SLX17D: broad matched cross-sectional predictive test, no portfolio fitting.
Prespecified fundamental and price factors, 1/3/12-month forward returns.
"""
import argparse,json,statistics
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_slx14a import finite,rank,boot
F1="cash_ttm_margin_change";F2="profit_ttm_change"
def avg(x):return float(np.mean(x)) if len(x) else None
def eval_scores(a,scores,h,scenario):
    # Rank IC and high-minus-low quintile. Also within price-momentum quintiles.
    values=np.array([r["returns"][h][scenario] for r in a]);v=pd.Series(values).rank(method="average").to_numpy()
    k=np.array([scores[r["ticker"]] for r in a])
    ic=float(np.corrcoef(k,v)[0,1]) if np.std(k)>0 and np.std(v)>0 else None
    ix=sorted(range(len(a)),key=lambda i:(-k[i],a[i]["ticker"]));n=len(a)//5
    quint=[avg(values[z]) for z in np.array_split(ix,5)]
    spread=avg(values[ix[:n]])-avg(values[ix[-n:]])
    mi=sorted(range(len(a)),key=lambda i:(-a[i]["mom"],a[i]["ticker"]))
    parts=[]
    for ids in np.array_split(mi,5):
        z=sorted(ids,key=lambda i:(-k[i],a[i]["ticker"]));n2=len(z)//5
        if n2>=5:parts.append(avg(values[z[:n2]])-avg(values[z[-n2:]]))
    return dict(ic=ic,spread=spread,quintiles=quint,within_mom=avg(parts) if parts else None)
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",required=True);p.add_argument("--panel",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    packets=[json.loads((Path(a.panel)/f"slx17a-{i}"/"panel.json").read_text()) for i in range(8)]
    assert len({z["identity_sha256"] for z in packets})==1
    rows=[r for z in packets for r in z["rows"]];assert len(rows)==8503
    assert not any(r["status"].startswith("NOT_ATTEMPTED") for z in packets for r in z["access"])
    dates,names,px,spy,m,hashes=load(a.root);ix={k:i for i,k in enumerate(names)}
    audit=json.loads(Path("evidence/slx15d_exit_audit_20261212.json").read_text())["result"]["rows"]
    cash=json.loads(Path("evidence/slx15d_primary_cash_terms_20261212.json").read_text())["cases"]
    verified={(e["ticker"],e["gap"]):x["cash"]/x["raw_close"] for x in cash for e in audit if e["ticker"]==x["ticker"] and e["last"]==x["last"]}
    yearrows=[]
    for y in range(2009,2025):
        g=[r for r in rows if r["year"]==y];t=pd.Timestamp(g[0]["date"]);j=dates.get_loc(t)
        ids=m[m.date==t].col_id.to_numpy(int);p0=px[j-252:j+1,ids];ok=np.isfinite(p0).all(axis=0);assert set(names[i] for i in ids[ok])=={r["ticker"] for r in g}
        for r in g:
            i=ix[r["ticker"]];r["mom"]=float(px[j,i]/px[j-252,i]-1);r["vol"]=float(np.std(np.diff(np.log(px[j-252:j+1,i])),ddof=1));r["returns"]={}
            for h in (1,3,12):
                end=dates.searchsorted((t.to_period("M")+h).end_time,side="right")-1
                assert end>j+1 and dates[end].to_period("M")==t.to_period("M")+h
                v=px[j+1:end+1,i]
                if not np.isfinite(v[0]):base=stress=0.
                else:
                    gap=np.flatnonzero(~np.isfinite(v))
                    if len(gap):
                        k=int(gap[0]);mult=verified.get((r["ticker"],str(dates[j+1+k].date())))
                        base=float(v[k-1]/v[0]-1) if mult is None else float(v[k-1]/v[0]*mult-1)
                        stress=-1. if mult is None else base
                    else:base=stress=float(v[-1]/v[0]-1)
                r["returns"][h]={"last_mark":base,"unresolved_zero":stress}
        for tier in ("broad","strict"):
            pool=sorted([r for r in g if r["cik"] and all(finite(r["change"].get(f)) for f in (F1,F2)) and (tier=="broad" or r["level"] in ("primary","two_source"))],key=lambda r:r["ticker"])
            seen=set();a0=[]
            for r in pool:
                if r["cik"] not in seen:seen.add(r["cik"]);a0.append(r)
            if len(a0)<.6*len(g):continue
            q1=rank(a0,lambda r:r["change"][F1]);q2=rank(a0,lambda r:r["change"][F2]);mm=rank(a0,lambda r:r["mom"]);ll=rank(a0,lambda r:-r["vol"]);q={k:(q1[k]+q2[k])/2 for k in q1}
            score={"cash_margin":q1,"profit":q2,"joint":q,"raw_mom":mm,"lowvol":ll,"divergence":{k:q[k]-mm[k] for k in q}}
            for fac,z in score.items():
                for h in (1,3,12):
                    for sc in ("last_mark","unresolved_zero"):
                        yearrows.append(dict(year=y,tier=tier,n=len(a0),factor=fac,horizon=h,scenario=sc,**eval_scores(a0,z,h,sc)))
    summary=[]
    for tier in ("broad","strict"):
      for fac in ("cash_margin","profit","joint","raw_mom","lowvol","divergence"):
       for h in (1,3,12):
        for sc in ("last_mark","unresolved_zero"):
            a0=[r for r in yearrows if (r["tier"],r["factor"],r["horizon"],r["scenario"])==(tier,fac,h,sc)]
            if not a0:continue
            s=[r["spread"] for r in a0];within=[r["within_mom"] for r in a0 if r["within_mom"] is not None]
            summary.append(dict(tier=tier,factor=fac,horizon=h,scenario=sc,n=len(a0),years=[r["year"] for r in a0],mean_ic=avg([r["ic"] for r in a0 if r["ic"] is not None]),mean_spread=avg(s),median_spread=float(np.median(s)),positive=sum(r>0 for r in s),ci=boot(s),within_mom=avg(within),mean_quintiles=[avg([r["quintiles"][j] for r in a0]) for j in range(5)]))
    res=dict(summary=summary,annual=yearrows,limits=["Full price-eligible universe, common complete-case fundamentals and 60% coverage. One issuer per CIK. All history seen. Forward T+1 entry close through month-end close, no interest or fees. Same incomplete exit settlement; no true shorting. Within momentum quintiles descriptive and not industry neutral. Multiple tests not multiplicity adjusted."])
    (out/"result.json").write_text(json.dumps(res,indent=2,allow_nan=False));print("SLX17D_RESULT "+json.dumps({k:v for k,v in res.items() if k!="annual"},separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
