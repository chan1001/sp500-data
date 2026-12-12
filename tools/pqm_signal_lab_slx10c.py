"""SLX10C: independent candidate identity source overlap; NOT admitted PIT mappings."""
import argparse,hashlib,json,io,urllib.request,re
from pathlib import Path
import pandas as pd,numpy as np
from pqm_signal_lab_sl04a import load
URL="https://raw.githubusercontent.com/lawcal/sp500-components-history/main/data/components_history.csv"
BLOB="c21dfdca53e0fc948c0c3ca640b6435de829861a"
def norm(x):return str(x).upper().replace(".","-").replace("/","-")
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--root",required=True);ap.add_argument("--out",required=True);a=ap.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    with urllib.request.urlopen(URL,timeout=30) as r:b=r.read()
    assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==BLOB,"candidate source changed"
    q=pd.read_csv(io.BytesIO(b),dtype=str).fillna("");assert {"symbol","cik","name","sector","date_added","date_removed","created_at"}<=set(q.columns)
    q["norm"]=q.symbol.map(norm);q["uncertain"]=q.date_added.str.contains("*",regex=False)|q.date_removed.str.contains("*",regex=False)
    for k in ("date_added","date_removed","created_at"):q[k+"_dt"]=pd.to_datetime(q[k].str.rstrip("*"),errors="coerce")
    q["valid_cik"]=q.cik.str.fullmatch(r"\d{10}")&q.cik.ne("0000000000")
    dates,names,px,spy,m,hashes=load(a.root);rows=[];missing=set();ambiguous=set();mapped=[]
    for t,g in m.groupby("date"):
        t=pd.Timestamp(t)
        if not(2009<=t.year<=2025 and t.month==12):continue
        j=dates.get_loc(t);ids=g.col_id.to_numpy(int);p=px[j-252:j+1,ids];ok=np.isfinite(p).all(axis=0)
        e=ids[ok];p=p[:,ok];top=e[np.lexsort((e,-(p[-1]/p[0]-1)))[:30]]
        active=q[(q.date_added_dt<=t)&(q.date_removed_dt.isna()|(q.date_removed_dt>t))&q.valid_cik]
        groups={k:v for k,v in active.groupby("norm")}
        def match(i):
            label=names[i];v=groups.get(norm(label))
            if v is None:return "missing",None
            c=v.cik.unique()
            if len(c)!=1:return "ambiguous",None
            strict=v[(v.created_at_dt<=t)&~v.uncertain]
            return ("strict" if len(strict) else "candidate"),c[0]
        res={i:match(i) for i in ids};r=dict(date=str(t.date()),members=len(ids),eligible=len(e),top30=len(top))
        for label,univ in (("all",ids),("eligible",e),("top30",top)):
            for k in ("strict","candidate","ambiguous","missing"):r[label+"_"+k]=int(sum(res[i][0]==k for i in univ))
        for i in top:
            k,c=res[i]
            if k=="missing":missing.add(names[i])
            if k=="ambiguous":ambiguous.add(names[i])
            if c:mapped.append(dict(date=str(t.date()),ticker=names[i],cik=c,status=k))
        rows.append(r)
    result=dict(source=URL,source_blob=BLOB,sha256=hashlib.sha256(b).hexdigest(),source_rows=len(q),valid_cik_rows=int(q.valid_cik.sum()),identity_candidates=rows,top30_missing=sorted(missing),top30_ambiguous=sorted(ambiguous),top30_unique_ciks=len({x["cik"] for x in mapped}),limits=["Source is Wikipedia revision reconstruction with manually backfilled CIKs and estimated dates. Strict means date interval, unstarred dates, created_at on or before anchor, unique CIK; still candidate, not independently verified historical issuer identity. No automatic suffix stripping; unresolved labels remain missing. No factor backtest."])
    (out/"slx10c.json").write_text(json.dumps(result,indent=2));(out/"candidate_top30.json").write_text(json.dumps(mapped,indent=2))
    print("SLX10C_RESULT "+json.dumps(result,separators=(",",":")),flush=True)
if __name__=="__main__":main()
