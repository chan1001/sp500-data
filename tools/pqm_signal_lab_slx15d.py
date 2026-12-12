"""SLX15D: audit all first-missing-quote events before any delisting return repair."""
import argparse,json,re
from pathlib import Path
import numpy as np,pandas as pd,duckdb
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_slx12 import read,norm,cik
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",required=True);p.add_argument("--out",required=True);a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    rows=[r for i in range(4) for r in json.loads(Path(f"evidence/slx13_panel_shard{i}.json").read_text())["result"]["rows"]]
    dates,names,px,spy,m,hashes=load(a.root);events,eh=read("events");events["cik0"]=events.cik.map(cik);events["norm"]=events.ticker.map(norm);events["when"]=pd.to_datetime(events.delist_date,errors="coerce")
    result=[]
    with duckdb.connect(":memory:") as db:
        db.read_parquet(str(Path(a.root)/"data/prices.parquet")).create_view("p")
        for r in rows:
            if not r["missing_exit"]:continue
            t=pd.Timestamp(r["date"]);j=dates.get_loc(t);i=names.index(r["ticker"]);end=dates.searchsorted(pd.Timestamp(r["year"]+1,12,31),side="right")-1
            v=px[j+1:end+1,i];bad=np.flatnonzero(~np.isfinite(v));assert len(bad) and bad[0]>0
            k=j+1+int(bad[0]);last=dates[k-1];gap=dates[k]
            raw=db.execute("SELECT close,adj_close,source FROM p WHERE ticker=? AND date=?",[r["ticker"],last.date()]).fetchall()
            assert len(raw)==1
            match=re.fullmatch(r"(.+)-(\d{6})(?:_crsp)?",r["ticker"]);base=match[1] if match else r["ticker"]
            cand=events[(events.norm==norm(base))&((events.when-gap).dt.days.abs()<=62)]
            if r["cik"]:cand=cand[cand.cik0==r["cik"]]
            records=[]
            for _,e in cand.iterrows():
                try:dlret=float(e.dlret);event_close=float(e.last_trade_close)
                except ValueError:dlret=None;event_close=None
                close_ok=event_close is not None and event_close>0 and abs(event_close/raw[0][0]-1)<=.01
                exact_date=e.last_trade_date==str(last.date())
                # Evidence admission only: even matched price/date and filing requires review of payout terms.
                records.append(dict(cik=e.cik0,sec_id=e.sec_id,bucket=e.bucket,confidence=e.confidence,delist_date=e.delist_date,last_trade_date=e.last_trade_date,accession=e.delist_filing_accession,dlret=dlret,dlret_method=e.dlret_method,payout=e.payout_per_share,stock_ratio=e.stock_ratio,review_flags=e.review_flags,raw_close_match=close_ok,exact_last_date=exact_date,payout_source=e.payout_source))
            result.append(dict(ticker=r["ticker"],date=r["date"],cik=r["cik"],last=str(last.date()),gap=str(gap.date()),raw_close=raw[0][0],adj_close=raw[0][1],resumes=bool(np.isfinite(v[bad[0]+1:]).any()),last_mark_return=r["ret"],candidates=records))
    res=dict(n=len(result),matched=sum(bool(x["candidates"]) for x in result),exact_price_date=sum(any(z["exact_last_date"] and z["raw_close_match"] for z in x["candidates"]) for x in result),resumes=sum(x["resumes"] for x in result),rows=result,event_sha256=eh,limits=["No third-party payout automatically admitted. Raw close check within 1% and exact last date are necessary but not sufficient. Event candidate may represent exchange transfer or incorrect issuer. First gap may be transient. Original filing and corporate actions required before changing returns."])
    (out/"result.json").write_text(json.dumps(res,indent=2,allow_nan=False));print("SLX15D_RESULT "+json.dumps(res,separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
