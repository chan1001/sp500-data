"""SLX33 read-only pilot diagnostics; no new SEC acquisition."""
import csv,gzip,json,hashlib,re,collections
from pathlib import Path
p=Path("lab32")
manifest={r["cik"]:r for r in json.loads((p/"raw/manifest.json").read_text())}
rows=[r for r in csv.DictReader((p/"panel.csv").open()) if r["sample"]=="cell"]
assert len(rows)==16
truth=lambda r,k:r[k]=="True"
stages={k:sum(truth(r,k) for r in rows) for k in ("id_pair","share_pair","basis_match","ni_linked","fcf_linked_nonfin")}
nonfin=[r for r in rows if r["group"]=="nonfinancial"];linked=[r for r in nonfin if truth(r,"id_pair")]
assert len(nonfin)==8
missing=[]
for r in nonfin:
    if r["capex"] and r["ocf"]:continue
    m=manifest[r["cik"]];b=(p/"raw"/(r["cik"]+".json.gz")).read_bytes()
    assert hashlib.sha256(b).hexdigest()==m["gzip_sha256"]
    raw=gzip.decompress(b);assert hashlib.sha256(raw).hexdigest()==m["sha256"]
    doc=json.loads(raw);assert int(doc["cik"])==int(r["cik"])
    candidates=[]
    for tag,entry in doc["facts"]["us-gaap"].items():
        if not re.search(r"operatingactivit|propertyplant|capitalexpenditur|productiveasset|oil.*gas.*(propert|asset)|property.*equipment",tag,re.I):continue
        facts=[x for x in entry.get("units",{}).get("USD",[]) if x.get("form")=="10-K" and x.get("accn")==r["accn"] and x.get("filed")==r["filed"] and x.get("start")==r["start"] and x.get("end")==r["end"]]
        if facts:candidates.append(dict(tag=tag,label=entry.get("label"),description=entry.get("description"),values=sorted(set(x["val"] for x in facts))))
    missing.append(dict(ticker=r["ticker"],date=r["date"],identity=truth(r,"id_pair"),missing=[k for k in ("capex","ocf") if not r[k]],accn=r["accn"],candidate_tags=candidates))
out=dict(mode="source_diagnostic_only",ni_stages=stages,ni_reasons=dict(collections.Counter(r["reason_ni"] for r in rows)),nonfinancial=len(nonfin),nonfinancial_linked=len(linked),linked_fcf=sum(truth(r,"fcf_linked_nonfin") for r in linked),missing=missing,limits=["Alternative labels are not approved substitutes; no gate changed.","Stratified pilot, not population coverage.","No return test."])
Path("lab33/pilot_diagnostics.json").write_text(json.dumps(out,indent=2)+"\n")
print("SLX33_PILOT",json.dumps(out),flush=True)
