"""SLX11A: source access and suffix-aware candidate bridge, not admitted issuer mapping."""
import argparse,hashlib,json,io,urllib.request,re,time
from pathlib import Path
import pandas as pd
from pqm_signal_lab_slx09b import get
from pqm_signal_lab_slx10c import URL,BLOB,norm
from pqm_signal_lab_sl04a import load
import numpy as np
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--root",required=True);ap.add_argument("--out",required=True);a=ap.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    with urllib.request.urlopen(URL,timeout=30) as r:b=r.read()
    assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==BLOB
    q=pd.read_csv(io.BytesIO(b),dtype=str).fillna("")
    q["norm"]=q.symbol.map(norm)
    for k in ("date_added","date_removed","created_at"):q[k+"_dt"]=pd.to_datetime(q[k].str.rstrip("*"),errors="coerce")
    q=q[q.cik.str.fullmatch(r"\d{10}")&q.cik.ne("0000000000")]
    sample_url="https://api.apify.com/v2/datasets/nKdbdRjuYPmBDPNJT/items?limit=200"
    try:
        raw=get(sample_url);data=json.loads(raw);assert isinstance(data,list)
        sample=dict(status="OK",n=len(data),fields=sorted(set().union(*(set(x) for x in data))) if data else [],sha256=hashlib.sha256(raw).hexdigest(),url=sample_url)
        (out/"apify_public_sample.json").write_bytes(raw)
    except Exception as e:sample=dict(status="BLOCKED",error=str(e),url=sample_url)
    dates,names,px,spy,m,hashes=load(a.root);result=[];probes={};allc=[]
    for t,g in m.groupby("date"):
        t=pd.Timestamp(t)
        if not(2009<=t.year<=2025 and t.month==12):continue
        j=dates.get_loc(t);ids=g.col_id.to_numpy(int);p=px[j-252:j+1,ids];ok=np.isfinite(p).all(axis=0);e=ids[ok];p=p[:,ok]
        top=e[np.lexsort((e,-(p[-1]/p[0]-1)))[:30]]
        active=q[(q.date_added_dt<=t)&(q.date_removed_dt.isna()|(q.date_removed_dt>t))]
        counts={"exact_unique":0,"suffix_candidate":0,"unresolved":0}
        for i in top:
            label=names[i];v=active[active.norm==norm(label)];status="exact_unique"
            if v.cik.nunique()!=1:
                status="unresolved";s=re.fullmatch(r"(.+)-(\d{6})(?:_crsp)?",label)
                if s:
                    base,end=s.groups();end=pd.to_datetime(end+"01",format="%Y%m%d")
                    # A finite removal date close to suffix is only candidate evidence.
                    v=active[(active.norm==norm(base))&active.date_removed_dt.notna()&
                             ((active.date_removed_dt-end).dt.days.abs()<=62)&(active.created_at_dt<=t)]
                    if v.cik.nunique()==1:status="suffix_candidate"
            counts[status]+=1
            if status!="unresolved":
                row=v.iloc[0];allc.append(dict(date=str(t.date()),ticker=label,cik=row.cik,name=row["name"],status=status))
                if status=="suffix_candidate":probes[row.cik]=row["name"]
        result.append(dict(date=str(t.date()),**counts))
    checks=[]
    # Only investigate recovered suffix candidates; confirm SEC issuer metadata, not security identity.
    for cik,name in sorted(probes.items()):
        url=f"https://data.sec.gov/submissions/CIK{cik}.json"
        try:
            raw=get(url);doc=json.loads(raw);assert int(doc["cik"])==int(cik)
            checks.append(dict(cik=cik,source_name=name,sec_name=doc.get("name"),tickers=doc.get("tickers"),former_names=doc.get("formerNames"),status="OK",sha256=hashlib.sha256(raw).hexdigest()))
        except Exception as e:checks.append(dict(cik=cik,source_name=name,status="BLOCKED",error=str(e)))
        time.sleep(.25)
    r=dict(status="CANDIDATE_ONLY",sample=sample,annual=result,unique_ciks=len({x["cik"] for x in allc}),suffix_unique_ciks=len(probes),sec_checks=checks,limits=["No paid Apify call. Public sample only. Suffix date tolerance 62 days is a candidate heuristic, not proven identity. SEC submissions establishes legal issuer metadata, not historical security mapping. No return tests."])
    (out/"slx11a.json").write_text(json.dumps(r,indent=2));(out/"candidates.json").write_text(json.dumps(allc,indent=2))
    print("SLX11A_RESULT "+json.dumps(r,separators=(",",":")),flush=True)
if __name__=="__main__":main()
