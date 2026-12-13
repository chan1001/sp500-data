"""SLX31 frozen asset snapshots, coverage-first, conditional fixed replay."""
import sys,json,gzip,math,collections
from pathlib import Path
from types import SimpleNamespace
import pandas as pd
import numpy as np
from normalize import D,flow,require
w=Path(sys.argv[1]);out=Path("lab31/results");out.mkdir(parents=True,exist_ok=True)
proof={(r["date"],r["ticker"],r["candidate"]) for r in json.load(gzip.open("lab19/results/identity_proofs.json.gz")) if r["stable"] and r["agrees"] and 0<r["age"]<=365 and r["last"]<r["date"]}
rows=[]; reasons=collections.Counter()
for i in range(8):
    audits={(r["date"],r["ticker"],r["cik"]):r["evidence"] for r in json.loads((w/f"slx17a-{i}"/"audit.json").read_text())}
    for r in json.loads((w/"clean"/f"slx17a-{i}"/"panel.json").read_text())["rows"]:
        k=(r["date"],r["ticker"],r["cik"]);cut=D(k[0])
        sic=r.get("sic_record");s=str(sic[1])[:2] if sic and len(str(sic[1]))==4 else "unknown"
        z=dict(date=k[0],ticker=k[1],cik=k[2] or "",year=cut.year,prior=k in proof,sic=s,asset=False)
        rows.append(z);ev=audits.get(k,{})
        found=[]
        for key in ("profit_ttm_change","cash_ttm_change"):
            a=ev.get(key,[])
            if not a:continue
            try:
                flow(a[:-1],cut)
                b=a[-1]
                require(b["tag"]=="Assets" and b["accn"] and b["end"]==a[0]["end"] and D(b["end"])<=D(b["filed"])<cut and math.isfinite(float(b["v"])) and float(b["v"])>0)
                require(349<=(D(a[0]["end"])-D(a[0]["start"])).days<=379)
                found.append(b)
            except (ValueError,KeyError,TypeError):reasons["invalid_asset_evidence"]+=1
        if not found:reasons["no_valid_annual_asset"]+=1;continue
        if any((f["end"],float(f["v"]))!=(found[0]["end"],float(found[0]["v"])) for f in found):reasons["conflicting_asset"]+=1;continue
        b=sorted(found,key=lambda f:(f["filed"],f["accn"]))[-1]
        z.update(asset=True,assets=float(b["v"]),end=b["end"],filed=b["filed"],accn=b["accn"])
assert len(rows)==8503 and len({(r["date"],r["ticker"]) for r in rows})==8503
counts=collections.Counter((r["year"],r["cik"]) for r in rows if r["cik"])
index={(r["year"],r["cik"]):r for r in rows if r["cik"] and counts[r["year"],r["cik"]]==1}
for r in rows:
    r["unique"]=bool(r["cik"] and counts[r["year"],r["cik"]]==1)
    p=index.get((r["year"]-1,r["cik"]))
    r["pair_available"]=bool(r["unique"] and r["asset"] and p and p["asset"])
    r["annual_pair"]=bool(r["pair_available"] and 349<=(D(r["end"])-D(p["end"])).days<=379)
    r["eligible"]=bool(r["annual_pair"] and r["prior"] and p["prior"])
    r["group"]="unknown" if r["sic"]=="unknown" else "financial" if 60<=int(r["sic"])<=67 else "nonfinancial"
    if r["annual_pair"]:
        r["growth"]=r["assets"]/p["assets"]-1
        r["prior_assets"]=p["assets"];r["prior_end"]=p["end"];r["prior_filed"]=p["filed"];r["prior_accn"]=p["accn"]
df=pd.DataFrame(rows)
assert not df.loc[df.eligible].duplicated(["year","cik"]).any()
metrics=dict(n=("ticker","size"),current_asset=("asset","sum"),pair_available=("pair_available","sum"),annual_pair=("annual_pair","sum"),eligible=("eligible","sum"))
cv=df.groupby("year").agg(**metrics)
cv["eligible_rate"]=cv.eligible/cv.n;cv["gate"]=cv.eligible>=.6*cv.n
cv.to_csv(out/"coverage.csv")
for g in ("group","sic"):
    a=df.groupby(["year",g]).agg(**metrics);a["eligible_rate"]=a.eligible/a.n;a.to_csv(out/f"coverage_{g}.csv")
df.to_csv(out/"panel.csv.gz",index=False,compression={"method":"gzip","mtime":0})
active=[int(y+1) for y,r in cv.iterrows() if r.gate and y<=2024]
summary=dict(mode="seen_history_only",active_years=active,reasons=dict(reasons),limits=["Different filing vintages; restatements not independently reconciled.","Historical identity proxy, not certified PIT.","Consecutive December snapshots only; excludes newly admitted securities without prior snapshot.","Growth of total assets, not ROIC or CapEx."])
print("SLX31_COVERAGE",cv.to_string(),flush=True)
if not active:
    summary["status"]="NO_ADMISSIBLE_REPLAY"
else:
    import engine
    from pqm_signal_lab_slx14a import rank
    by={(r["date"],r["ticker"]):r for r in rows}
    def select(a,tier):
        pool=[r for r in a if by[r["date"],r["ticker"]]["eligible"]]
        n=len(pool);on=n>=.6*len(a);keys=("raw_matched","low_growth","growth_blend")
        picks={k:["SPY"] for k in ("SPY",*keys)};stat=dict(n=len(a),covered=n,active=on)
        if on:
            m=rank(pool,lambda r:r["mom"]);g=rank(pool,lambda r:-by[r["date"],r["ticker"]]["growth"])
            for k,s in zip(keys,(m,g,{t:.5*m[t]+.5*g[t] for t in m})):
                picks[k]=sorted(s,key=lambda t:(-s[t],t))[:20]
            labels={r["ticker"]:by[r["date"],r["ticker"]]["sic"] for r in pool}
            stat["selection_sic"]={k:dict(collections.Counter(labels[t] for t in picks[k])) for k in keys}
        return picks,stat
    a=SimpleNamespace(root=w/"input",panel=w/"clean",bridge="evidence/sl02b_frozen_state_bridge.json",targets="evidence/sl03b2_frozen_target_bridge.json",out=out,tier="asset_growth_prior365")
    res=engine.run(a,select)
    nav=pd.read_csv(out/"nav.csv.gz",index_col=0,parse_dates=True)
    annual=nav.groupby(nav.index.year).last().pct_change(fill_method=None)
    pairs=[]
    for sc in ("primary","cost30","unresolved_zero"):
        for k in ("low_growth","growth_blend"):
            x=np.log1p(annual.loc[active,k+"__"+sc])-np.log1p(annual.loc[active,"raw_matched__"+sc])
            pairs.append(dict(arm=k,scenario=sc,years=active,annual_log_delta=x.tolist(),mean=float(x.mean()),wins=int((x>0).sum()),drop_best2=float(x.sort_values().iloc[:-2].mean()) if len(x)>2 else None))
    summary.update(status="EXPLORATORY_REPLAY",pairs=pairs)
(out/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
print("SLX31_RESULT",json.dumps(summary),flush=True)
