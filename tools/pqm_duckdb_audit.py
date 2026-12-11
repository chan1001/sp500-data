"""Read-only DuckDB integrity audit. Does not rebuild market.duckdb or alter raw inputs."""
import argparse
import hashlib
import json
import csv
from pathlib import Path

def digest(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()

def checks(con):
    queries={
      "duplicate_price_keys":"""SELECT count(*) FROM (SELECT ticker,date FROM prices GROUP BY 1,2 HAVING count(*)>1)""",
      "invalid_price_keys":"""SELECT count(*) FROM prices WHERE ticker IS NULL OR trim(ticker)='' OR date IS NULL""",
      "invalid_membership_intervals":"""SELECT count(*) FROM membership WHERE ticker IS NULL OR trim(ticker)='' OR start IS NULL OR ("end" IS NOT NULL AND "end"<=start)""",
      "overlapping_membership_intervals":"""SELECT count(*) FROM (SELECT *, max(coalesce("end",DATE '9999-12-31')) OVER (PARTITION BY ticker ORDER BY start,coalesce("end",DATE '9999-12-31') ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) prior_end FROM membership) WHERE start<prior_end""",
      "invalid_adjusted_member_prices":"""SELECT count(*) FROM prices p WHERE EXISTS (SELECT 1 FROM membership m WHERE p.ticker=m.ticker AND p.date>=m.start AND (m."end" IS NULL OR p.date<m."end")) AND (adj_close IS NULL OR NOT isfinite(adj_close) OR adj_close<=0)""",
      "members_without_any_price_in_interval":"""SELECT count(*) FROM membership m WHERE NOT EXISTS (SELECT 1 FROM prices p WHERE p.ticker=m.ticker AND p.date>=m.start AND (m."end" IS NULL OR p.date<m."end"))""",
    }
    return {k:int(con.execute(sql).fetchone()[0]) for k,sql in queries.items()}

def audit(root):
    import duckdb
    root=Path(root)
    paths={"prices":root/"data/prices.parquet","membership":root/"data/universe/membership_intervals.parquet"}
    missing=[str(p) for p in paths.values() if not p.is_file()]
    if missing:
        return {"status":"BLOCKED","missing":missing}
    before={k:digest(p) for k,p in paths.items()}
    with duckdb.connect(":memory:") as con:
        for name,path in paths.items():
            con.read_parquet(str(path)).create_view(name)
        result=checks(con)
        coverage=con.execute("SELECT count(*),count(DISTINCT ticker),min(date),max(date) FROM prices").fetchone()
        gaps=con.execute("""SELECT m.ticker,cast(m.start AS VARCHAR),cast(m."end" AS VARCHAR),
            CASE WHEN m.start>bounds.last_date THEN 'AFTER_PRICE_CUTOFF'
                 WHEN m."end"<=bounds.first_date THEN 'BEFORE_PRICE_COVERAGE'
                 ELSE 'WITHIN_OR_OVERLAPPING_PRICE_COVERAGE' END AS scope,
            (SELECT cast(min(p.date) AS VARCHAR) FROM prices p WHERE p.ticker=m.ticker),
            (SELECT cast(max(p.date) AS VARCHAR) FROM prices p WHERE p.ticker=m.ticker)
            FROM membership m CROSS JOIN (SELECT min(date) first_date,max(date) last_date FROM prices) bounds
            WHERE NOT EXISTS (SELECT 1 FROM prices p WHERE p.ticker=m.ticker AND p.date>=m.start AND (m."end" IS NULL OR p.date<m."end"))
            ORDER BY m.start,m.ticker""").fetchall()
        gap_details=[dict(zip(("ticker","start","end","scope","ticker_first_price","ticker_last_price"),r)) for r in gaps]
        result["intervals_without_price_within_coverage"]=sum(g["scope"]=="WITHIN_OR_OVERLAPPING_PRICE_COVERAGE" for g in gap_details)
        result["intervals_outside_price_coverage"]=sum(g["scope"]!="WITHIN_OR_OVERLAPPING_PRICE_COVERAGE" for g in gap_details)
        # SPY dates are an observed session proxy, not an independently certified exchange calendar.
        con.execute("CREATE TEMP VIEW proxy_sessions AS SELECT DISTINCT date FROM prices WHERE ticker='SPY'")
        proxy=con.execute("SELECT count(*),min(date),max(date) FROM proxy_sessions").fetchone()
        proxy_missing=None
        if proxy[0]:
            con.execute("""CREATE TEMP VIEW missing_proxy_days AS
                SELECT m.ticker,s.date FROM membership m JOIN proxy_sessions s
                ON s.date>=m.start AND (m."end" IS NULL OR s.date<m."end")
                ANTI JOIN prices p ON p.ticker=m.ticker AND p.date=s.date""")
            # Classify using observed preceding/following bars within membership, not guessed recovery prices.
            con.execute("""CREATE TEMP VIEW missing_gap_details AS
                SELECT g.ticker,g.date,m.start,m."end",
                    (SELECT max(p.date) FROM prices p WHERE p.ticker=g.ticker AND p.date<g.date AND p.date>=m.start) AS prior_bar,
                    (SELECT min(p.date) FROM prices p WHERE p.ticker=g.ticker AND p.date>g.date AND (m."end" IS NULL OR p.date<m."end")) AS next_bar
                FROM missing_proxy_days g JOIN membership m ON g.ticker=m.ticker AND g.date>=m.start AND (m."end" IS NULL OR g.date<m."end")""")
            rows=con.execute("""SELECT ticker,date,start,"end",prior_bar,next_bar,
                CASE WHEN prior_bar IS NULL AND next_bar IS NULL THEN 'NO_IN_INTERVAL_BAR'
                     WHEN prior_bar IS NULL THEN 'LEADING_GAP'
                     WHEN next_bar IS NULL AND "end" IS NOT NULL THEN 'TRAILING_GAP_CLOSED_INTERVAL'
                     WHEN next_bar IS NULL THEN 'TRAILING_GAP_OPEN_INTERVAL'
                     ELSE 'INTERNAL_GAP' END AS gap_type
                FROM missing_gap_details ORDER BY date,ticker""").fetchall()
            keys=("ticker","date","start","end","prior_bar","next_bar","type")
            details=[dict(zip(keys,[str(v) if v is not None else None for v in row])) for row in rows]
            classes={}
            for item in details: classes[item["type"]]=classes.get(item["type"],0)+1
            proxy_missing={"count":int(con.execute("SELECT count(*) FROM missing_proxy_days").fetchone()[0]),
                           "classes":classes,"details":details,
                           "note":"Closed-interval tail gaps may reflect mergers or membership effective-date differences, not proven until independently reconciled."}
        proxy_check={"sessions":int(proxy[0]),"start":str(proxy[1]),"end":str(proxy[2]),"missing":proxy_missing,
                     "scope":"SPY observed date proxy, excludes dates before SPY and may miss exchange sessions absent from SPY itself"}
        if proxy_missing is not None: result["missing_member_days_spy_proxy"]=proxy_missing["count"]
    after={k:digest(p) for k,p in paths.items()}
    if before!=after:
        return {"status":"BLOCKED","reason":"inputs changed during audit"}
    sidecars={}
    for name in ("no_trade_days.csv","exit_gaps.csv","recycled_tickers.csv"):
        candidates=[root/"data"/name,root/name]
        found=[p for p in candidates if p.is_file()]
        sidecars[name]={"status":"PRESENT_NOT_SEMANTICALLY_VERIFIED" if len(found)==1 else "MISSING_OR_AMBIGUOUS",
                        "files":[{"path":str(p),"sha256":digest(p)} for p in found]}
    no_trade_keys=set(); exit_tickers=set()
    for name,sidecar in sidecars.items():
        if len(sidecar["files"])==1:
            p=Path(sidecar["files"][0]["path"])
            with p.open(newline="",encoding="utf-8-sig") as handle:
                reader=csv.DictReader(handle)
                sidecar["columns"]=reader.fieldnames
                rows=list(reader); sidecar["row_count"]=len(rows)
                if name=="no_trade_days.csv": no_trade_keys={(r["ticker"],r["date"][:10]) for r in rows}
                if name=="exit_gaps.csv": exit_tickers={r["ticker"] for r in rows}
    if proxy_missing is not None:
        for row in proxy_missing["details"]:
            row["no_trade_sidecar_exact_match"]=(row["ticker"],row["date"][:10]) in no_trade_keys
            row["exit_sidecar_ticker_match_only"]=row["ticker"] in exit_tickers
        proxy_missing["exact_no_trade_matches"]=sum(r["no_trade_sidecar_exact_match"] for r in proxy_missing["details"])
        proxy_missing["exit_ticker_matches_only"]=sum(r["exit_sidecar_ticker_match_only"] for r in proxy_missing["details"])
    hard={k:v for k,v in result.items() if k not in ("members_without_any_price_in_interval","intervals_outside_price_coverage")}
    # Out-of-coverage intervals must be reported, but are not defects in an in-range price join.
    # Never report PASS: the snapshot end and calendar proxy limit the scope.
    status="BLOCKED" if not coverage[0] else "FAIL" if any(hard.values()) else "PARTIAL"
    return {"status":status,
            "hard_checks":hard,
            "observed_session_proxy":proxy_check,
            "interval_gap_details":gap_details,
            "input_sha256":before,"checks":result,
            "coverage":{"rows":coverage[0],"tickers":coverage[1],"first":str(coverage[2]),"last":str(coverage[3])},
            "sidecars":sidecars,
            "limitations":["No independent exchange-session calendar or PIT availability audit yet.",
                           "Sidecar presence is not proof that halts, recycled identifiers or exit gaps are handled by the strategy.",
                           "No economic return certification. No inputs modified."]}

def selftest():
    import duckdb
    with duckdb.connect(":memory:") as c:
        c.execute("CREATE TABLE prices(ticker VARCHAR,date DATE,adj_close DOUBLE)")
        c.execute("CREATE TABLE membership(ticker VARCHAR,start DATE,\"end\" DATE)")
        c.execute("INSERT INTO prices VALUES ('A','2020-01-02',100),('A','2020-01-03',101)")
        c.execute("INSERT INTO membership VALUES ('A','2020-01-01','2020-02-01')")
        assert not any(checks(c).values())
        c.execute("INSERT INTO prices VALUES ('A','2020-01-02',100),('A','2020-01-04',NULL)")
        c.execute("INSERT INTO membership VALUES ('A','2020-01-15','2020-03-01'),('B','2020-01-01','2020-02-01')")
        r=checks(c)
        assert r["duplicate_price_keys"]==1 and r["invalid_adjusted_member_prices"]==1
        assert r["overlapping_membership_intervals"]==1 and r["members_without_any_price_in_interval"]==2
    return {"status":"PASS","scope":"synthetic checks only"}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",default=".")
    p.add_argument("--selftest",action="store_true")
    a=p.parse_args()
    result=selftest() if a.selftest else audit(a.root)
    print(json.dumps(result,indent=2,allow_nan=False))
    return int(result["status"] not in ("PASS","PARTIAL"))

if __name__=="__main__":
    raise SystemExit(main())
