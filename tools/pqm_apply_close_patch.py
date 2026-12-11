"""Build a separate, reproducible close-only DuckDB research database.
Never rewrites mirror Parquet or claims universe-wide current coverage.
"""
import argparse, hashlib, json, math
from pathlib import Path
import duckdb
def digest(p):
    with open(p,"rb") as f:
        h=hashlib.sha256()
        for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    return h.hexdigest()
def build(root,patch,out):
    root,patch,out=Path(root),Path(patch),Path(out)
    p=root/"data/prices.parquet"; m=root/"data/universe/membership_intervals.parquet"
    j=json.loads(patch.read_text())
    if digest(p)!=j["base_prices_sha256"] or digest(m)!=j["base_membership_sha256"]:
        raise ValueError("BASE_CHANGED: revalidate patch against new mirror; never blindly append")
    if out.exists(): raise FileExistsError(out)
    tmp=out.with_suffix(".tmp.duckdb")
    if tmp.exists(): raise FileExistsError(tmp)
    try:
        with duckdb.connect(str(tmp)) as c:
            c.read_parquet(str(p)).create_view("base")
            c.read_parquet(str(m)).create_view("members")
            anchor=c.execute("SELECT close,adj_close FROM base WHERE ticker=? AND date::DATE=?",[j["ticker"],j["anchor"]["date"]]).fetchall()
            if len(anchor)!=1 or any(abs(float(x)-j["anchor"][k])>0.005 for x,k in zip(anchor[0],("close","adj_close"))): raise ValueError("anchor mismatch")
            # Preserve base adjustment scale, rather than silently splice vendor levels.
            scale=float(anchor[0][1])/float(anchor[0][0])
            dates=[b["date"] for b in j["bars"]]
            if dates!=["2026-12-04","2026-12-07","2026-12-08","2026-12-09","2026-12-10"]: raise ValueError("unexpected session list")
            c.execute("CREATE TABLE verified_close_patch(ticker VARCHAR,date DATE,close DOUBLE,adj_close DOUBLE,primary_url VARCHAR,secondary_url VARCHAR)")
            for b in j["bars"]:
                if not (b["low"]<=min(b["open"],b["close"])<=max(b["open"],b["close"])<=b["high"] and b["close"]==b["close_secondary"]==b["adj_close_source"] and b["close"]>0): raise ValueError("inconsistent quote")
                if c.execute("SELECT count(*) FROM base WHERE ticker=? AND date::DATE=?",[j["ticker"],b["date"]]).fetchone()[0]: raise ValueError("patch overlaps base")
                if c.execute('SELECT count(*) FROM members WHERE ticker=? AND start::DATE<=?::DATE AND ("end" IS NULL OR "end"::DATE>?::DATE)',[j["ticker"],b["date"],b["date"]]).fetchone()[0]!=1: raise ValueError("unverified membership")
                c.execute("INSERT INTO verified_close_patch VALUES (?,?,?,?,?,?)",[j["ticker"],b["date"],b["close"],b["close"]*scale,j["sources"]["primary"],j["sources"]["secondary"]])
            c.execute("CREATE TABLE research_close AS SELECT ticker,date::DATE AS date,close::DOUBLE AS close,adj_close::DOUBLE AS adj_close,'mirror' AS provenance FROM base UNION ALL SELECT ticker,date,close,adj_close,'verified_patch' FROM verified_close_patch")
            c.execute('CREATE TABLE membership_intervals AS SELECT * FROM members')
            c.execute("CREATE VIEW v_research_sp500_close AS SELECT p.* FROM research_close p JOIN membership_intervals m ON p.ticker=m.ticker AND p.date>=m.start::DATE AND (m.\"end\" IS NULL OR p.date<m.\"end\"::DATE)")
            c.execute("CREATE TABLE patch_metadata AS SELECT ? AS base_sha256,? AS membership_sha256,? AS patch_sha256,? AS full_market_cutoff,? AS patch_cutoff",[digest(p),digest(m),digest(patch),"2026-12-03","2026-12-10"])
            before=c.execute("SELECT count(*) FROM base").fetchone()[0]; after=c.execute("SELECT count(*) FROM research_close").fetchone()[0]
            assert after-before==len(dates)
            assert c.execute("SELECT count(*) FROM (SELECT ticker,date FROM research_close GROUP BY 1,2 HAVING count(*)>1)").fetchone()[0]==0
            assert c.execute("SELECT count(*) FROM v_research_sp500_close WHERE ticker='RKT' AND date>=DATE '2026-12-04'").fetchone()[0]==5
            c.execute("DROP VIEW base");c.execute("DROP VIEW members")
            result={"status":"PASS_SCOPED","base_rows":before,"derived_rows":after,"rkt_rows_added":5,"full_market_cutoff":"2026-12-03","rkt_cutoff":"2026-12-10","anchor_scale":scale,"patch_sha256":digest(patch)}
        tmp.replace(out)
        return result
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",required=True);p.add_argument("--patch",default="patches/rkt_20261204_20261210.json");p.add_argument("--out",required=True);a=p.parse_args()
    print(json.dumps(build(a.root,a.patch,a.out),indent=2))
