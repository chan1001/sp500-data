"""One bounded public academic dataset metadata request. No files downloaded."""
import datetime as dt,hashlib,json,urllib.request,urllib.error
from pathlib import Path
o=Path("lab56/results");o.mkdir(exist_ok=True,parents=True)
url="https://dataverse.harvard.edu/api/datasets/:persistentId/?persistentId=doi:10.7910/DVN/VH6GVH"
r={"source":url,"utc":dt.datetime.now(dt.timezone.utc).isoformat(),"status":"not_admitted"}
try:
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"PQM public academic research metadata"}),timeout=20) as f:b=f.read(8_000_001)
    assert 0<len(b)<=8_000_000
    (o/"metadata.json").write_bytes(b);r.update(sha256=hashlib.sha256(b).hexdigest(),bytes=len(b))
    j=json.loads(b);assert j["status"]=="OK"
    d=j["data"];v=d["latestVersion"];assert v["versionState"]=="RELEASED"
    r.update(doi=d["persistentUrl"],version=f'{v["versionNumber"]}.{v["versionMinorNumber"]}',release=v.get("releaseTime"),license=v.get("license"),terms=v.get("termsOfUse"),fileAccessRequest=v.get("fileAccessRequest"))
    files=[]
    for x in v["files"]:
        a=x["dataFile"];files.append(dict(label=x.get("label"),id=a.get("id"),filename=a.get("filename"),size=a.get("filesize"),restricted=x.get("restricted"),checksum=a.get("checksum"),description=x.get("description"),contentType=a.get("contentType")))
    r.update(status="metadata_only",files=files,total_bytes=sum(x["size"] or 0 for x in files))
except Exception as e:r["error"]=repr(e)
(o/"summary.json").write_text(json.dumps(r,indent=2,ensure_ascii=False)+"\n")
print(json.dumps(r),flush=True)
