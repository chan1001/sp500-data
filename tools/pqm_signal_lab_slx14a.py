"""SLX14A: annual changes and predeclared veto tests on fixed SLX13 artifacts."""
import argparse,json,math,statistics,random
from pathlib import Path
from datetime import date
F=["income_improve","ocf_improve","margin_improve","cash_margin_improve","accrual_improve","improve3"]
def finite(x):return isinstance(x,(int,float)) and math.isfinite(x)
def features(z,cut):
    if z is None:return {}
    c,p=z["fields"],z["prior"]
    for v in list(c.values())+list(p.values()):
        if v:assert date.fromisoformat(v["filed"])<cut
    def val(s,k):return s[k]["v"] if s.get(k) and finite(s[k]["v"]) else None
    def same(k):return c.get(k) and p.get(k) and c[k]["tag"]==p[k]["tag"]
    def diff(k):
        a,b=val(c,k),val(p,k)
        return a-b if a is not None and b is not None and same(k) else None
    def div(a,b):return a/b if a is not None and b is not None and b>0 else None
    a,b=val(c,"assets"),val(p,"assets");den=(a+b)/2 if a is not None and b is not None and min(a,b)>0 else None
    ni,oc=diff("income"),diff("ocf")
    def margin(k):
        if not same("revenue") or not same(k):return None
        x,y=div(val(c,k),val(c,"revenue")),div(val(p,k),val(p,"revenue"))
        return x-y if x is not None and y is not None else None
    return dict(income_improve=div(ni,den),ocf_improve=div(oc,den),margin_improve=margin("income"),cash_margin_improve=margin("ocf"),accrual_improve=div(oc-ni,den) if oc is not None and ni is not None else None)
def rank(pool,fn):
    s=sorted(pool,key=lambda r:(-fn(r),r["ticker"]));d={};i=0
    while i<len(s):
        j=i+1
        while j<len(s) and fn(s[j])==fn(s[i]):j+=1
        for r in s[i:j]:d[r["ticker"]]=1-(i+j-1)/(2*(len(s)-1))
        i=j
    return d
def mean(x):return statistics.mean(x) if x else None
def cagr(x):return math.prod(1+r for r in x)**(1/len(x))-1 if x else None
def boot(x):
    if len(x)<5:return None
    rng=random.Random(20261212);v=[]
    for _ in range(3000):
        q=[]
        while len(q)<len(x):
            i=rng.randrange(len(x));q.extend((x[i],x[(i+1)%len(x)]))
        v.append(mean(q[:len(x)]))
    v.sort();return [v[75],v[2925]]
def run(rows,facnames=F):
    results=[];annual=[];coverage=[]
    def good(r,f):return all(finite(r["change"].get(k)) for k in (["income_improve","ocf_improve","margin_improve"] if f=="improve3" else [f]))
    def top(a,key=lambda r:r["mom"]):return sorted(a,key=lambda r:(-key(r),r["ticker"]))[:6]
    for y in range(2009,2026):
        a=[r for r in rows if r["year"]==y]
        coverage.append(dict(year=y,counts={f:sum(good(r,f) for r in a) for f in facnames}))
    for tier in ("broad","strict"):
      for gate in (24,18):
       for f in facnames:
        yr=[]
        for y in range(2009,2025):
            allr=[r for r in rows if r["year"]==y]
            pool=[r for r in allr if good(r,f) and (tier=="broad" or r["level"] in ("primary","two_source"))]
            if len(pool)<gate:continue
            m=rank(pool,lambda r:r["mom"])
            if f=="improve3":
                fs=[rank(pool,lambda r:r["change"][k]) for k in ("income_improve","ocf_improve","margin_improve")]
                q={r["ticker"]:mean([z[r["ticker"]] for z in fs]) for r in pool}
            else:q=rank(pool,lambda r:r["change"][f])
            bottom=set(r["ticker"] for r in sorted(pool,key=lambda r:(q[r["ticker"]],r["ticker"]))[:math.floor(len(pool)/5)])
            arms={"raw":top(pool),"full":top(allr),"quality":top(pool,lambda r:q[r["ticker"]]),"blend50":top(pool,lambda r:.5*m[r["ticker"]]+.5*q[r["ticker"]]),"blend25":top(pool,lambda r:.75*m[r["ticker"]]+.25*q[r["ticker"]]),"veto20":top([r for r in pool if r["ticker"] not in bottom]),"veto_full":top([r for r in allr if r["ticker"] not in bottom])}
            z=dict(year=y,n=len(pool),selections={k:[r["ticker"] for r in v] for k,v in arms.items()})
            for scenario in ("ret","ret_stress"):
                z[scenario]={k:mean([r[scenario] if r[scenario] is not None else 0 for r in v]) for k,v in arms.items()}
            yr.append(z)
        for method in ("quality","blend50","blend25","veto20","veto_full"):
            baseline="full" if method=="veto_full" else "raw"
            for scenario in ("ret","ret_stress"):
                a=[z[scenario][method] for z in yr];b=[z[scenario][baseline] for z in yr];delta=[x-y for x,y in zip(a,b)]
                results.append(dict(tier=tier,gate=gate,factor=f,method=method,baseline=baseline,scenario=scenario,n=len(a),years=[z["year"] for z in yr],mean_delta=mean(delta),compound=cagr(a),baseline_compound=cagr(b),wins=sum(d>0 for d in delta),ci=boot(delta),early=mean([d for d,z in zip(delta,yr) if z["year"]<=2016]),late=mean([d for d,z in zip(delta,yr) if z["year"]>=2017]),worst=min(a) if a else None,baseline_worst=min(b) if b else None))
        annual.append(dict(tier=tier,gate=gate,factor=f,rows=yr))
    return dict(coverage=coverage,results=results,annual=annual)
def main():
    p=argparse.ArgumentParser();p.add_argument("--inputs",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    root=Path(a.inputs);out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    rows=[];facts={}
    for i in range(4):
        q=json.loads((root/f"slx13-{i}"/"slx13_panel.json").read_text());assert q["shard"]==i;rows+=q["rows"]
        for r in json.loads((root/f"slx13-{i}"/"slx13_facts.json").read_text()):
            k=(r["date"],r["ticker"],r["cik"]);assert k not in facts;facts[k]=r["data"]
    assert len(rows)==510 and len({(r["date"],r["ticker"]) for r in rows})==510
    for r in rows:
        r["change"]=features(facts.get((r["date"],r["ticker"],r["cik"])),date.fromisoformat(r["date"]))
    result=run(rows);result["limits"]=["Income and cash-flow changes scaled by same average assets, NOT exact change in ROA/OCF-ROA (third balance sheet absent). No growth acceleration claimed. Annual same-period data only. Same SLX13 return assumptions and identity limitations. Veto_full retains missing-fundamental stocks; other methods compared with matched pool. Noncontiguous years, no costs or actual portfolio NAV. Multiple exploratory tests; no independent validation."]
    (out/"slx14a.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX14A_RESULT "+json.dumps({k:v for k,v in result.items() if k!="annual"},separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
