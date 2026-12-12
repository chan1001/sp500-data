"""SLX10A: inspect historical security identity bridge, without promoting current tickers to PIT."""
import argparse,json,hashlib,io,zipfile,urllib.request
from pathlib import Path
import pandas as pd
from pqm_signal_lab_slx09b import get
def main():
    p=argparse.ArgumentParser();p.add_argument("--archive",required=True);p.add_argument("--out",required=True);a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    res={}
    with zipfile.ZipFile(a.archive) as z:
        manifest=json.loads(z.read("manifest.json"));decl={r["name"]:r for r in manifest["files"]}
        res["assets"]=list(decl)
        def read(n):
            b=z.read("assets/"+n);assert hashlib.sha256(b).hexdigest()==decl[n]["sha256"];return b
        m=pd.read_parquet(io.BytesIO(read("membership_intervals.parquet")))
        res["membership"]=dict(columns=list(m.columns),rows=len(m),tickers=int(m.ticker.nunique()),sample=json.loads(m.head(3).to_json(orient="records",date_format="iso")))
        for n in ("crsp_identity.csv","members.parquet","recycled_tickers.csv"):
            if n not in decl:continue
            b=read(n);d=pd.read_parquet(io.BytesIO(b)) if n.endswith("parquet") else pd.read_csv(io.BytesIO(b),dtype=str)
            res[n]=dict(columns=list(d.columns),rows=len(d),nonnull={k:int(d[k].notna().sum()) for k in d},sample=json.loads(d.head(8).to_json(orient="records",date_format="iso")))
            if "ticker" in d:res[n]["tickers"]=int(d.ticker.nunique())
        for n in ("crsp_identity.csv","members.parquet"):
            if n not in decl:continue
            b=read(n);d=pd.read_parquet(io.BytesIO(b)) if n.endswith("parquet") else pd.read_csv(io.BytesIO(b),dtype=str)
            cols={c.lower():c for c in d.columns}
            if "ticker" in cols and "cik" in cols:
                u=d[[cols["ticker"],cols["cik"]]].dropna().drop_duplicates();res[n]["distinct_ticker_cik"]=len(u);res[n]["ambiguous_tickers"]=int((u.groupby(cols["ticker"])[cols["cik"]].nunique()>1).sum())
        m["start"]=pd.to_datetime(m.start);m["end"]=pd.to_datetime(m.end)
        try:
            url="https://www.sec.gov/files/company_tickers.json";b=get(url);j=json.loads(b)
            current=pd.DataFrame(j.values());assert {"ticker","cik_str","title"}<=set(current.columns)
            current["norm"]=current.ticker.str.upper().str.replace(".","-",regex=False)
            current=current.drop_duplicates(["norm","cik_str"]);counts=current.groupby("norm").cik_str.nunique();good=set(counts[counts==1].index)
            rec=set()
            if "recycled_tickers.csv" in decl:
                q=pd.read_csv(io.BytesIO(read("recycled_tickers.csv")),dtype=str);rec=set(q.ticker)
            rows=[]
            for y in range(2009,2026):
                t=pd.Timestamp(y,12,30);members=set(m.loc[(m.start<=t)&(m.end.isna()|(m.end>t)),"ticker"])
                norm=lambda x:x.upper().replace(".","-")
                candidate={x for x in members if norm(x) in good and x not in rec}
                rows.append(dict(year=y,members=len(members),current_unique_candidates=len(candidate),fraction=len(candidate)/len(members)))
            res["current_ticker_map"]=dict(status="OK",url=url,sha256=hashlib.sha256(b).hexdigest(),rows=len(current),annual=rows,warning="Candidate upper bound only; not historical identity proof.")
        except Exception as e:res["current_ticker_map"]=dict(status="BLOCKED",error=str(e))
    (out/"slx10a.json").write_text(json.dumps(res,indent=2));print("SLX10A_RESULT "+json.dumps(res,separators=(",",":")),flush=True)
if __name__=="__main__":main()
