"""SLX17C: historical SEC SIC mirror feasibility, not admitted sector map."""
import argparse,hashlib,urllib.request,json
from pathlib import Path
import pandas as pd,duckdb
BASE="https://huggingface.co/datasets/syncster-data/economic-data/resolve/main/sec/financial_statements/sub/"
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    rows=[];samples={"320193","789019","19617","34088","104169"}
    for period in ("2009q4","2014q4","2019q4","2024q4"):
        url=BASE+period+".parquet";r=dict(period=period,url=url)
        try:
            with urllib.request.urlopen(url,timeout=35) as resp:
                b=resp.read(25_000_001)
            assert len(b)<=25_000_000
            r["sha256"]=hashlib.sha256(b).hexdigest();file=out/(period+".parquet");file.write_bytes(b)
            with duckdb.connect(":memory:") as c:
                z=c.read_parquet(str(file));z.create_view("sub")
                cols=set(z.columns);assert {"adsh","cik","name","sic","filed","form","period"}<=cols
                n=c.execute("select count(*) from sub").fetchone()[0]
                d=c.execute("""select cast(cik as varchar) cik, cast(sic as varchar) sic, cast(filed as varchar) filed, form, adsh, name from sub
                where try_cast(cik as bigint) in (320193,789019,19617,34088,104169) and form in ('10-K','10-Q','10-K/A','10-Q/A') order by filed,cik""").df()
                count=c.execute("""select count(*) from sub where form in ('10-K','10-Q','10-K/A','10-Q/A') and try_cast(sic as integer) between 100 and 9999""").fetchone()[0]
                r.update(status="OK",n=n,valid_sic_form_rows=count,samples=d.fillna("").to_dict("records"))
            file.unlink()
        except Exception as e:r.update(status="BLOCKED",error=str(e))
        rows.append(r)
    res=dict(rows=rows,limits=["Third-party rehost; metadata field and access pilot only. Need accession-level comparison against official filings before using. Not actual PIT sector coverage or sector-neutral backtest."])
    (out/"result.json").write_text(json.dumps(res,indent=2,default=str));print("SLX17C_RESULT "+json.dumps(res,separators=(",",":"),default=str),flush=True)
if __name__=="__main__":main()
