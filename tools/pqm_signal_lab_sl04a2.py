"""SL04A2, post-A exploratory robustness, no new optimized parameters.
All 12 calendar start-month cohorts, T+1 to T+1 12 months; each cohort
nonoverlapping, cohorts share observations. Same raw/vol-matched thirds as A.
In raw top30, six fixed 5-stock rank strata; take best factor in each.
Compare with random one-per-stratum expectation and raw top6, not a strategy.
Dec cohort randomization diagnostic conditional on stratum, all 5 factors.
Zero and -100% missing-endpoint scenarios; no actual delisting certification.
"""
import argparse,hashlib,json
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04a import FACTORS,outcome

def stats(a):
    a=np.asarray(a,float)
    return {"n":len(a),"mean":float(a.mean()),"median":float(np.median(a)),"positive":int((a>0).sum())} if len(a) else {"n":0,"mean":None,"median":None,"positive":0}

def run(panel):
    panel=panel[panel.valid12&(panel.eligible/panel.universe>=.90)].copy()
    rows=[];nulls=[]
    rng=np.random.default_rng(20261211)
    for t,g in panel.groupby("date"):
        for factor in FACTORS:
            pool=g[np.isfinite(g[factor])]
            if len(pool)<30:continue
            top=pool.sort_values(["raw","ticker"],ascending=[False,True]).head(30)
            strata=[top.iloc[i:i+5] for i in range(0,30,5)]
            best=pd.concat([s.sort_values([factor,"ticker"],ascending=[False,True]).head(1) for s in strata])
            orig=top.head(6)
            direct=top.sort_values([factor,"ticker"],ascending=[False,True]).head(6)
            cells=[]
            for _,v in pool[pool.band<4].groupby("band"):
                v=v.copy();v["vband"]=v.vol.gt(v.vol.median()).astype(int)
                for _,a in v.groupby("vband"):
                    a=a.sort_values([factor,"ticker"],ascending=[False,True]);n=len(a)//3
                    if n>=3:cells.append((a.iloc[:n],a.iloc[-n:],n))
            for mode in ("zero","stress","observed"):
                deltas=[]
                for a,b,n in cells:
                    ar=outcome(a,12,mode);br=outcome(b,12,mode)
                    if mode=="observed" and (np.isfinite(ar).sum()<3 or np.isfinite(br).sum()<3):continue
                    deltas.append((float(np.nanmean(ar)-np.nanmean(br)),n))
                if not deltas:continue
                matched=sum(d*n for d,n in deltas)/sum(n for _,n in deltas)
                vals=[outcome(a,12,mode) for a in (best,orig,direct,top)]
                if mode=="observed":
                    if not all(np.isfinite(a).any() for a in vals):continue
                    av,bv,dv,rv=map(np.nanmean,vals)
                else:av,bv,dv,rv=map(np.mean,vals)
                rows.append({"date":t,"factor":factor,"mode":mode,"matched":matched,"stratified_vs_random":float(av-rv),
                    "stratified_vs_raw6":float(av-bv),"direct_vs_raw6":float(dv-bv),
                    "direct_vs_random":float(dv-rv),"stratified_return":float(av),"random_expectation":float(rv),
                    "raw6_return":float(bv),"matched_weight":sum(n for _,n in deltas)})
                if t.month==12 and mode in ("zero","stress"):
                    # Direct random draw one each from six fixed strata.
                    draws=np.stack([outcome(a,12,mode)[rng.integers(0,5,2000)] for a in strata]).mean(axis=0)-rv
                    nulls.append((factor,mode,t,float(av-rv),draws))
    d=pd.DataFrame(rows)
    result=[]
    for (factor,mode),g in d.groupby(["factor","mode"]):
        for k in ("matched","stratified_vs_random","stratified_vs_raw6","direct_vs_raw6"):
            phases=[{"month":int(m),**stats(v[k])} for m,v in g.groupby(g.date.dt.month)]
            means=[v["mean"] for v in phases]
            recent=g[g.date.dt.year>=2020]
            recent_phases=[{"month":int(m),**stats(v[k])} for m,v in recent.groupby(recent.date.dt.month)]
            rs=[v["mean"] for v in recent_phases]
            dec=g[g.date.dt.month==12]
            result.append({"factor":factor,"mode":mode,"key":k,"positive_month_cohorts":sum(v>0 for v in means),
                "cohort_median":float(np.median(means)),"cohort_min":min(means),"cohort_max":max(means),
                "recent_positive_cohorts":sum(v>0 for v in rs),"recent_cohort_median":float(np.median(rs)),
                "december":stats(dec[k]),"phases":phases,"recent_phases":recent_phases})
    placebo=[]
    for f in FACTORS:
        for mode in ("zero","stress"):
            v=[x for x in nulls if x[0]==f and x[1]==mode]
            obs=float(np.mean([x[3] for x in v]))
            a=np.stack([x[4] for x in v]).mean(axis=0)
            placebo.append({"factor":f,"mode":mode,"n":len(v),"observed":obs,
                "null_p05":float(np.quantile(a,.05)),"null_p95":float(np.quantile(a,.95)),
                "upper_tail_fraction":float(((a>=obs).sum()+1)/(len(a)+1))})
    return d,{"status":"EXPLORATORY_SEEN_SAMPLE","summary":result,"placebo":placebo,
      "limits":["post-A hypotheses; all history seen; 12 cohorts share years and stocks, not independent tests",
        "random one-per-stratum conditional on realized returns is a descriptive diagnostic, not a formal significance test",
        "annual snapshot returns, no costs, no actual sector constraints or strategy risk overlays",
        "selection within strata tests factor relative to matched random expectation; raw6 comparison changes ranking exposure",
        "observed-only outcome sensitivity susceptible to missing endpoint selection bias"]}

def main():
    p=argparse.ArgumentParser();p.add_argument("--panel",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    panel=pd.read_csv(a.panel,parse_dates=["date"],float_precision="round_trip")
    assert len(panel)==156157 and panel.date.nunique()==313
    assert not panel.duplicated(["date","ticker"]).any()
    assert panel.valid12.dtype==bool
    d,r=run(panel)
    original=json.loads(Path("evidence/sl04a_momentum_quality_20261211.json").read_text())["result"]
    for a1 in original["matched"]:
        if a1["h"]!=12 or a1["controls"]!="raw_vol":continue
        a2=next(v for v in r["summary"] if v["factor"]==a1["factor"] and v["mode"]==a1["mode"] and v["key"]=="matched")
        assert a1["n"]==a2["december"]["n"]
        np.testing.assert_allclose(a1["mean"],a2["december"]["mean"],atol=1e-12,rtol=0,err_msg=str(a1))
    r["december_parity"]="PASS all 15 matched comparisons"
    r["source_panel_sha256"]=hashlib.file_digest(open(a.panel,"rb"),"sha256").hexdigest()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    d.to_csv(out/"sl04a2_daily.csv",index=False)
    (out/"sl04a2.json").write_text(json.dumps(r,indent=2,allow_nan=False))
    # Compact logged result, full phase rows in the artifact.
    print("SL04A2_RESULT "+json.dumps({**r,"summary":[{k:v for k,v in x.items() if k not in ("phases","recent_phases")} for x in r["summary"]]},separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
