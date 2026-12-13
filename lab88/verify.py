"""SLX88: verify archived queue adjudication against exact original blobs.
Run from repository root. Does not change any original records or registry.
"""
import csv,gzip,json,re,subprocess
from pathlib import Path
root=Path("lab88/results")
s=json.loads((root/"summary.json").read_text())
for p,h in s["source_blobs"].items():
    assert subprocess.check_output(["git","hash-object",p],text=True).strip()==h,p
def rows(p):
    return [json.loads(x) for x in Path(p).read_text().splitlines()]
with gzip.open("lab83/results/remaining_labels.jsonl.gz","rt") as f:
    q=[json.loads(x) for x in f]
resolved=rows(root/"resolved.jsonl")
remaining=rows(root/"remaining.jsonl")
def key(r):return tuple(r[k] for k in ("path","blob","field","label"))
assert len({key(r) for r in q})==len(q)==434
assert sorted(q,key=key)==sorted([{k:v for k,v in r.items() if k!="adjudication"} for r in resolved]+remaining,key=key)
assert len(resolved)==135 and len(remaining)==299
assert sum(r["records"] for r in resolved)==255 and sum(r["records"] for r in remaining)==1292
d=list(csv.DictReader(open("lab55/results/decisions.csv")))
a=list(csv.DictReader(open("lab55/results/attribution.csv")))
assert len(d)==len(a)==60
def qnum(s):
    m=re.fullmatch(r"(\d{4})Q([1-4])",s)
    return 4*int(m[1])+int(m[2])-1
for i,(x,y) in enumerate(zip(d,a)):
    assert qnum(x["quarter"])==qnum(x["signal"])+1
    assert x["bound"]<x["formation"]<x["execution"]
    assert not i or qnum(x["signal"])==qnum(d[i-1]["signal"])+1
    for k in "quarter signal bound formation execution tight demand credit joint vote stale".split():assert x[k]==y[k]
st=json.loads(Path("lab27/results/stagger/result.json").read_text())["records"]
for r in resolved:
    t=r["adjudication"]
    assert r["blob"]==s["source_blobs"][r["path"]]
    assert t["code_blob"]==s["source_blobs"][t["code"]]
    if t["status"]=="PARAMETER_CONTEXT":
        assert r["field"]=="signal" and r["records"]==1 and t["ids"]==[]
        assert r["path"] in ("lab55/results/decisions.csv","lab55/results/attribution.csv")
        assert sum(x["signal"]==r["label"] for x in d)==1
    else:
        assert t["status"]=="SOURCE_COMPONENTS" and t["ids"]==["C06","C07"]
        assert r["path"]=="lab27/results/stagger/result.json" and r["field"]=="arm"
        m=re.fullmatch(r"single(6|12|20)_(3|6|9|12)",r["label"])
        n=re.fullmatch(r"single24(?:_(mar|jun|sep))?",r["label"])
        slots,month=(int(m[1]),int(m[2])) if m else (24,{"mar":3,"jun":6,"sep":9,None:12}[n[1]])
        assert (slots,month)==(t["slots"],t["formation_month"])
        z=[x for x in st if x["arm"]==r["label"]]
        assert len(z)==len({(x["model"],x["scenario"]) for x in z})==r["records"]==9
assert sum(r["adjudication"]["status"]=="PARAMETER_CONTEXT" for r in resolved)==120
assert sum(r["adjudication"]["status"]=="SOURCE_COMPONENTS" for r in resolved)==15
assert len(json.loads(Path("lab82/registry_v1.json").read_text())["rows"])==97
print("SLX88 source-specific adjudication PASS")
