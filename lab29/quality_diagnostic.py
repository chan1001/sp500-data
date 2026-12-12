"""SLX29: fixed seen-history quality diagnostics. Read-only frozen inputs; output lab29/results."""
import sys,json,collections,hashlib
from pathlib import Path
from types import SimpleNamespace
import pandas as pd
import numpy as np
import engine
from pqm_signal_lab_slx14a import rank
w=Path(sys.argv[1])
out=Path("lab29/results")
out.mkdir(parents=True,exist_ok=True)
q=pd.read_csv(w/"quality.csv",dtype={"date":str,"ticker":str,"cik":str})
assert len(q)==8503 and not q.duplicated(["date","ticker"]).any()
assert set(q.eligible.unique())<={True,False}
qmap={(r.date,r.ticker):r for r in q.itertuples(index=False)}
rows=[r for i in range(8) for r in json.loads((w/"clean"/f"slx17a-{i}"/"panel.json").read_text())["rows"]]
assert len(rows)==8503
def sic(r):
    z=r.get("sic_record")
    return str(z[1])[:2] if z and len(str(z[1]))==4 else "unknown"
def group(s):
    return "unknown" if s=="unknown" else "financial" if 60<=int(s)<=67 else "nonfinancial"
def qual(r):
    z=qmap[(r["date"],r["ticker"])]
    assert (pd.isna(z.cik) and not r["cik"]) or z.cik==r["cik"], (r["date"],r["ticker"],z.cik,r["cik"])
    return z
cv=[]
for r in rows:
    z=qual(r);s=sic(r)
    cv.append(dict(date=r["date"],ticker=r["ticker"],sic=s,group=group(s),prior=z.prior,matched=z.matched,eligible=z.eligible))
df=pd.DataFrame(cv)
for key in ("sic","group"):
    z=df.groupby(["date",key]).agg(n=("ticker","size"),prior=("prior","sum"),matched=("matched","sum"),eligible=("eligible","sum")).reset_index()
    z["eligible_rate"]=z.eligible/z.n
    z.to_csv(out/f"coverage_{key}.csv",index=False)
print("SLX29_COVERAGE",df.groupby(["date","group"]).eligible.agg(["size","sum"]).to_string(),flush=True)
def selector(a,tier):
    pool=[r for r in a if qual(r).eligible]
    n=len(pool)
    assert len({r["cik"] for r in pool})==n
    on=n>=.6*len(a)
    keys=("raw_matched","quality","quality_blend")
    picks={k:["SPY"] for k in ("SPY",*keys)}
    stat=dict(n=len(a),covered=n,active=on)
    if on:
        assert n>=20 and all(np.isfinite(qual(r).quality) for r in pool)
        m=rank(pool,lambda r:r["mom"]); q=rank(pool,lambda r:qual(r).quality)
        for k,s in zip(keys,(m,q,{t:.5*m[t]+.5*q[t] for t in m})):
            picks[k]=sorted(s,key=lambda t:(-s[t],t))[:20]
        by={r["ticker"]:r for r in pool}
        stat["pool_groups"]=dict(collections.Counter(group(sic(r)) for r in pool))
        stat["selection_groups"]={k:dict(collections.Counter(group(sic(by[t])) for t in picks[k])) for k in keys}
        stat["selection_sic"]={k:dict(collections.Counter(sic(by[t]) for t in picks[k])) for k in keys}
    return picks,stat
a=SimpleNamespace(root=w/"input",panel=w/"clean",bridge="evidence/sl02b_frozen_state_bridge.json",targets="evidence/sl03b2_frozen_target_bridge.json",out=out,tier="quality_prior365")
res=engine.run(a,selector)
nav=pd.read_csv(out/"nav.csv.gz",index_col=0,parse_dates=True)
annual=nav.groupby(nav.index.year).last().pct_change(fill_method=None)
active=[x["year"]+1 for x in res["coverage"] if x["active"] and x["year"]<=2024]
assert active==list(range(2020,2026)), active
pairs=[]
for sc in ("primary","cost30","unresolved_zero"):
    for k in ("quality","quality_blend"):
        x=np.log1p(annual.loc[active,k+"__"+sc])-np.log1p(annual.loc[active,"raw_matched__"+sc])
        pairs.append(dict(arm=k,scenario=sc,years=active,annual_log_delta=x.tolist(),mean=float(x.mean()),wins=int((x>0).sum()),drop_best2=float(x.sort_values().iloc[:-2].mean())))
(out/"active_pairs.json").write_text(json.dumps(dict(mode="seen_history_only",pairs=pairs,limits=["Only six active annual observations; fallback years do not establish alpha.","No industry-neutral performance or independently certified PIT identities.","Sector coverage and composition descriptive; no significance claims.","R35 adapter research proxy, not production."]),indent=2,allow_nan=False))
print("SLX29_PAIRS",(out/"active_pairs.json").read_text(),flush=True)
