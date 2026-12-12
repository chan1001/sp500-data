"""SLX24A: robustness audit of existing SLX23 NAV and annual cohorts."""
import argparse,json,math
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl04b3b4 import bootstrap
from pqm_signal_lab_slx03c2 import cash_series
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",required=True);p.add_argument("--out",required=True);a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    dates,names,px,spy,m,hashes=load(a.root);ix={k:i for i,k in enumerate(names)}
    cr,_=cash_series(dates,out)
    audit=json.loads(Path("evidence/slx15d_exit_audit_20261212.json").read_text())["result"]["rows"]
    terms=json.loads(Path("evidence/slx15d_primary_cash_terms_20261212.json").read_text())["cases"]
    verified={(e["ticker"],e["gap"]):x["cash"]/x["raw_close"] for x in terms for e in audit if e["ticker"]==x["ticker"] and e["last"]==x["last"]}
    records=[];attrib=[]
    for n in (6,12,20):
        root=Path("lab23/results")/f"neutral_{n}";res=json.loads((root/"result.json").read_text());nav=pd.read_csv(root/"nav.csv.gz",index_col=0,parse_dates=True);d=nav.index
        for name,base in (("dual_res","dual"),("dual_res","raw"),("dual_res","raw_res"),("fusion_nocash","dual_res"),("vote","raw"),("vote","dual"),("mix_dual_res","R35"),("mix_fusion_nocash","R35"),("mix_vote","R35")):
            for sc in ("primary","cost30","unresolved_zero"):
                z=np.log(nav[name+"__"+sc]/nav[base+"__"+sc]);yr=z.diff().dropna().groupby(d[1:].year).sum()
                assert len(yr)==16
                m0=z.resample("ME").last()
                def roll(h):
                    v=(m0-m0.shift(h)).dropna()*12/h
                    return dict(n=len(v),win=float((v>1e-12).mean()),median=float(v.median()),worst=float(v.min()))
                loo=[float(yr.drop(y).mean()) for y in yr.index]
                top=yr.sort_values(ascending=False);ci=next(q for q in bootstrap(m0.diff().dropna()) if q["block"]==12) if sc=="primary" else None
                records.append(dict(n=n,model=name,base=base,scenario=sc,mean=float(yr.mean()),wins=int((yr>1e-12).sum()),annual={str(y):float(v) for y,v in yr.items()},loo_min=min(loo),loo_max=max(loo),without_best2=float(top.iloc[2:].mean()),best_year=int(top.index[0]),best2=top.iloc[:2].to_dict(),roll3=roll(36),roll5=roll(60),ci=[ci["lo"],ci["hi"]] if ci else None))
        # Exact next-close entry to next December close; no fees; proceeds earn
        # cash thereafter. Cohort attribution excludes first-session gap vs NAV.
        for mode,base in (("dual_res","dual"),("dual_res","raw"),("vote","raw"),("vote","dual")):
            for sc in ("last_mark","zero"):
                yearly=[];changes=[]
                for r in res["coverage"]:
                    y=r["year"]
                    if y>2024:continue
                    j=dates.searchsorted(pd.Timestamp(f"{y}-12-31"),side="right")-1
                    end=dates.searchsorted(pd.Timestamp(f"{y+1}-12-31"),side="right")-1
                    A=set(r["picks"][mode]);B=set(r["picks"][base]);assert len(A)==len(B)==n
                    def total(t):
                        v=px[j+1:end+1,ix[t]]
                        if not np.isfinite(v[0]):return float(np.prod(1+cr[j+2:end+1])-1)
                        gap=np.flatnonzero(~np.isfinite(v))
                        if len(gap):
                            k=int(gap[0]);assert k>0
                            mult=verified.get((t,str(dates[j+1+k].date())),0. if sc=="zero" else 1.)
                            return float(v[k-1]/v[0]*mult*np.prod(1+cr[j+2+k:end+1])-1)
                        return float(v[-1]/v[0]-1)
                    for t in sorted(A-B):changes.append(dict(year=y+1,ticker=t,sign=1,contribution=total(t)/n))
                    for t in sorted(B-A):changes.append(dict(year=y+1,ticker=t,sign=-1,contribution=-total(t)/n))
                    aa=[total(t) for t in A];bb=[total(t) for t in B]
                    yearly.append(dict(year=y+1,delta=float(np.mean(aa)-np.mean(bb)),overlap=len(A&B)))
                assert abs(sum(z["delta"] for z in yearly)-sum(z["contribution"] for z in changes))<1e-8
                # Aggregate differential stock-year contributions (not independent attribution causal).
                ch=sorted(changes,key=lambda x:-x["contribution"]);total=sum(x["contribution"] for x in ch)
                attrib.append(dict(n=n,model=mode,base=base,scenario=sc,yearly=yearly,mean=float(total/16),without_top3=float((total-sum(x["contribution"] for x in ch[:3]))/16),top5=ch[:5],bottom5=ch[-5:],mean_overlap=float(np.mean([x["overlap"] for x in yearly])),changes=changes))
    res=dict(records=records,attribution=attrib,limits=["NAV leave-one-year-out is diagnostic, not retraining or investable counterfactual. Rolling overlapping windows not independent. Stock-year cohort contribution uses first session close to last year close, excludes fees and first session gap, six cash settlements, unverified exits last mark or zero. Removing top contributions is an attribution diagnostic, not a revised strategy. All historical samples seen."])
    (out/"result.json").write_text(json.dumps(res,indent=2,allow_nan=False))
    print("SLX24A_RESULT "+json.dumps(dict(records=records,attribution=[{k:v for k,v in x.items() if k!="changes"} for x in attrib]),separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
