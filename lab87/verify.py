"""SLX87: reproduce archive-only diagnostics; run from repository root.
No stock-level replay, no modification of sealed inputs or SLX28.
"""
import json, math, itertools, subprocess
from pathlib import Path
paths=["lab86/results/annual_attribution.json","lab19/results/result.json","lab19/results/identity.json","lab19/diagnostics.json"]
expected=["d3652eeaccc1110912e30bb767fec80c1ff618bf","59c2dd177ed0b47198aeb036c97309a1bb42af29","261ece153e2347c91a8afbe68935606a7ef2c7dc","17e08e44fbcb887e9b067ab7afdb5998d3e558de"]
for p,h in zip(paths,expected):
    assert subprocess.check_output(["git","hash-object",p],text=True).strip()==h
annual,sel,identity,diag=[json.loads(Path(p).read_text()) for p in paths]
saved=json.loads(Path("lab87/results/diagnostics.json").read_text())
for r in saved["stat"]:
    s=next(x for x in annual["results"] if x["scenario"]==r["scenario"])
    d=[x["logRelative"] for x in s["years"] if 2021<=x["year"]<=2025]
    total=sum(d); top=sorted(d,reverse=True)
    p=sum(sum(v*z for v,z in zip(d,sign))>=total-1e-12 for sign in itertools.product([-1,1],repeat=5))/32
    for key,val in dict(exact_one_sided_sign_flip_p=p,cumulative_relative=math.expm1(total),excluding_2024_25=math.expm1(sum(d[:3])),excluding_best_two=math.expm1(total-sum(top[:2])),best_two_share=sum(top[:2])/total).items():
        assert math.isclose(r[key],val,abs_tol=1e-12),key
active=[x for x in sel["coverage"] if x["year"]<=2024 and x["margin_prior365"]["active"]]
assert len(active)==len(saved["holdings"])==5
for x,r in zip(active,saved["holdings"]):
    p=x["picks"]["margin_prior365"]; m=x["picks"]["margin_mom_prior365"]; b=x["picks"]["margin_broad"]
    i=next(y for y in identity["coverage"] if y["year"]==x["year"])
    assert r["formation"]==x["year"] and r["picks"]==p and r["control"]==m
    assert len(set(p))==len(set(m))==20
    assert r["overlap_momentum"]==len(set(p)&set(m))
    assert r["overlap_broad"]==len(set(p)&set(b))
    assert math.isclose(r["coverage"],x["margin_prior365"]["n"]/i["n"],abs_tol=1e-12)
    assert r["prior92"]==i["prior92"]
assert saved["matched_momentum_archived"]==[x for x in diag["results"] if x["model"] in ("margin_prior365","mix_margin_prior365")]
print("SLX87 archived diagnostics parity PASS")
