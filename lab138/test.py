"""Fixed historical diagnostic. No tuning. Same eligible momentum universe, remove lowest fifth by cash margin change."""
import research as r
import sys,json
from pathlib import Path
old=r.selector
def select(rows,tier):
    base,stats=old(rows,tier)
    pool=[];seen=set()
    for x in sorted(rows,key=lambda x:x["ticker"]):
        if not x["cik"] or x["cik"] in seen or not r.finite(x["change"][r.F]) or not x["prior_identity"]:continue
        seen.add(x["cik"]);pool.append(x)
    assert len(pool)==stats["margin_prior365"]["n"]
    baseline=base["margin_mom_prior365"]
    veto=baseline
    if baseline!=["SPY"]:
        bottom={x["ticker"] for x in sorted(pool,key=lambda x:(x["change"][r.F],x["ticker"]))[:len(pool)//5]}
        m=r.rank(pool,lambda x:x["mom"])
        order=sorted(m,key=lambda k:(-m[k],k))
        assert order[:20]==baseline
        veto=[k for k in order if k not in bottom][:20]
    return dict(SPY=["SPY"],raw_all=base["raw_all"],raw_matched=baseline,veto=veto),stats
r.selector=select
r.main()
out=Path(sys.argv[sys.argv.index("--out")+1])
z=json.loads((out/"result.json").read_text())
z["limits"]=["Top20 same prior365 pool, bottom fifth excluded by cash margin change, missing excluded on both sides. SPY fallback. Seen history. R35 mix proxy only."]
(out/"result.json").write_text(json.dumps(z))
