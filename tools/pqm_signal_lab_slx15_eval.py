"""SLX15B/C: full-universe neutral missing ranks, chronological no-skip evaluation."""
import argparse,json,math,statistics,random
from pathlib import Path
from datetime import date
from pqm_signal_lab_slx14a import features,rank,mean,cagr,boot,finite
ANNUAL=["cash_margin_improve","accrual_improve","ocf_improve"]
QUARTER=["profit_ttm_change","cash_ttm_change","accrual_ttm_change","cash_ttm_margin_change","revenue_ttm_growth","profit_q_accel","revenue_q_accel","cash_q_accel","profit_q_yoy","revenue_q_yoy","cash_q_yoy","annual_roa_change"]
def load_annual(root):
    rows=[];facts={}
    for i in range(4):
        q=json.loads((root/f"slx13-{i}"/"slx13_panel.json").read_text());rows+=q["rows"]
        for r in json.loads((root/f"slx13-{i}"/"slx13_facts.json").read_text()):
            k=(r["date"],r["ticker"],r["cik"]);assert k not in facts;facts[k]=r["data"]
    for r in rows:r["change"]=features(facts.get((r["date"],r["ticker"],r["cik"])),date.fromisoformat(r["date"]))
    return rows
def load_quarter(root):
    return [r for i in range(4) for r in json.loads((root/f"slx15-{i}"/"panel.json").read_text())["rows"]]
def select(a,fac,tier,weight,gate,method,shuffle=None):
    pool=[r for r in a if finite(r["change"].get(fac)) and (tier=="broad" or r["level"] in ("primary","two_source"))]
    raw=sorted(a,key=lambda r:(-r["mom"],r["ticker"]))[:6]
    if len(pool)<gate:return raw,False,len(pool)
    m=rank(a,lambda r:r["mom"]);q=rank(pool,lambda r:r["change"][fac])
    if shuffle is not None:
        keys=sorted(q);values=[q[k] for k in keys];shuffle.shuffle(values);q=dict(zip(keys,values))
    if method=="blend":key=lambda r:(1-weight)*m[r["ticker"]]+weight*q.get(r["ticker"],.5)
    elif method=="veto": 
        banned={k for k,v in q.items() if v<.2}
        a=[r for r in a if r["ticker"] not in banned];key=lambda r:m[r["ticker"]]
    else:raise ValueError(method)
    return sorted(a,key=lambda r:(-key(r),r["ticker"]))[:6],True,len(pool)
def evaluate(rows,factors,mode):
    assert len(rows)==510 and len({(r["date"],r["ticker"]) for r in rows})==510
    groups={y:[r for r in rows if r["year"]==y] for y in range(2009,2026)}
    assert all(len(a)==30 for a in groups.values())
    for a in groups.values():assert len({r["ticker"] for r in a})==30
    results=[];detail=[]
    def ret(a,scenario):return mean([r[scenario] if r[scenario] is not None else 0 for r in a])
    for fac in factors:
      for tier in ("broad","strict"):
       for gate in (18,24):
        for method,weight in (("blend",.25),("blend",.10),("veto",0)):
         annual=[]
         for y in range(2009,2025):
            a=groups[y];raw=sorted(a,key=lambda r:(-r["mom"],r["ticker"]))[:6]
            chosen,active,n=select(a,fac,tier,weight,gate,method)
            annual.append(dict(year=y,n=n,active=active,changed=len({r["ticker"] for r in raw}^{r["ticker"] for r in chosen})//2,raw=[r["ticker"] for r in raw],chosen=[r["ticker"] for r in chosen],returns={s:{"raw":ret(raw,s),"chosen":ret(chosen,s)} for s in ("ret","ret_stress")}))
         for scenario in ("ret","ret_stress"):
          for bp in (0,30):
            # Conservative full round-trip 2*bp applied to both sleeves, no differential turnover model.
            a=[(1+z["returns"][scenario]["chosen"])*(1-2*bp/10000)-1 for z in annual]
            b=[(1+z["returns"][scenario]["raw"])*(1-2*bp/10000)-1 for z in annual]
            d=[x-y for x,y in zip(a,b)]
            def part(lo,hi):
                aa=[x for z,x in zip(annual,a) if lo<=z["year"]<=hi];bb=[x for z,x in zip(annual,b) if lo<=z["year"]<=hi];return dict(n=len(aa),delta=mean([x-y for x,y in zip(aa,bb)]),cagr=cagr(aa),baseline=cagr(bb))
            results.append(dict(factor=fac,tier=tier,gate=gate,method=method,weight=weight,scenario=scenario,bp=bp,n=len(d),active=sum(z["active"] for z in annual),changed=sum(z["changed"] for z in annual),delta=mean(d),cagr=cagr(a),baseline=cagr(b),wins=sum(x>1e-12 for x in d),losses=sum(x< -1e-12 for x in d),ci=boot(d),worst=min(a),baseline_worst=min(b),early=part(2009,2016),late=part(2017,2024)))
         detail.append(dict(factor=fac,tier=tier,gate=gate,method=method,weight=weight,annual=annual))
    # Predefined permutation comparison: shuffle observed fundamental ranks within each year;
    # not a valid causal p value for retrospectively selected factors.
    perm=[]
    for fac in factors:
        rng=random.Random(20261212);actual=[];random_means=[];raws=[];pools=[]
        for y in range(2009,2025):
            a=groups[y];base=sorted(a,key=lambda r:(-r["mom"],r["ticker"]))[:6];raws.append(ret(base,"ret"))
            z,_,_=select(a,fac,"broad",.25,18,"blend");actual.append(ret(z,"ret")-raws[-1])
            pools.append(a)
        for _ in range(500):
            dd=[]
            for a,base in zip(pools,raws):
                z,_,_=select(a,fac,"broad",.25,18,"blend",rng);dd.append(ret(z,"ret")-base)
            random_means.append(mean(dd))
        perm.append(dict(factor=fac,actual=mean(actual),null_mean=mean(random_means),fraction_null_ge_actual=sum(x>=mean(actual) for x in random_means)/len(random_means)))
    coverage=[dict(year=y,counts={f:sum(finite(r["change"].get(f)) for r in a) for f in factors}) for y,a in groups.items()]
    return dict(mode=mode,coverage=coverage,results=results,permutation=perm,detail=detail,limits=["Full Top30 each year, no sample-year skipping; missing scores neutral, below gate fallback pure momentum. Annual return snapshots omit first trading-day gap between cohorts and cash interest, not continuous daily NAV. Cost 30bps per side assumes entire sleeve round trip, equal drag. Retrospective candidate identity and last-mark/zero-recovery assumptions. Permutation descriptive, not independent OOS or multiplicity-adjusted. No new production changes."])
def main():
    p=argparse.ArgumentParser();p.add_argument("--inputs",required=True);p.add_argument("--mode",choices=("annual","quarter"),required=True);p.add_argument("--out",required=True);a=p.parse_args()
    rows=load_annual(Path(a.inputs)) if a.mode=="annual" else load_quarter(Path(a.inputs));res=evaluate(rows,ANNUAL if a.mode=="annual" else QUARTER,a.mode)
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True);(out/"result.json").write_text(json.dumps(res,indent=2,allow_nan=False))
    # Summaries only, full experiment retained in artifact.
    print("SLX15_EVAL "+json.dumps({k:v for k,v in res.items() if k!="detail"},separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
