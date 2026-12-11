"""SL-02A: point-in-time market breadth, research observation only.
Pre-registration: 2000-2025 seen sample. MA50/150/200 fractions, advance/decline,
SPY 252-session high with breadth50 falling vs 20 sessions ago. No optimization.
Returns measured from T+1 close to T+1+h close, h=5,20,60. Compare fixed
breadth bins (<40%, 40-60%, >60%), within SPY MA200 regime; fixed-grid
nonoverlapping subsamples per horizon. No trades or changes to frozen PQM.
"""
import argparse
import hashlib
import json
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd

WINDOWS=(50,150,200)
START="2000-01-01"
END="2025-12-31"
COVERAGE=.95

def features(con, windows=WINDOWS):
    # SPY observed sessions are a proxy, NOT certified NYSE calendar.
    con.execute("""CREATE TEMP TABLE sessions AS
      SELECT date, row_number() OVER(ORDER BY date) AS sid
      FROM prices WHERE ticker='SPY' AND date<=DATE '2025-12-31'""")
    con.execute("""CREATE TEMP TABLE bars AS SELECT p.ticker,p.date,s.sid,
      CASE WHEN isfinite(p.adj_close) AND p.adj_close>0
       AND coalesce(p.source,'')<>'carried-patch' AND n.ticker IS NULL
       AND r.ticker IS NULL THEN p.adj_close END AS px
      FROM prices p JOIN sessions s USING(date)
      LEFT JOIN no_trade n ON p.ticker=n.ticker AND p.date=n.date
      LEFT JOIN recycled r ON p.ticker=r.ticker
      WHERE p.ticker='SPY' OR EXISTS (SELECT 1 FROM membership m WHERE m.ticker=p.ticker)""")
    roll=[]
    for w in windows:
        frame=f"PARTITION BY ticker ORDER BY sid ROWS BETWEEN {w-1} PRECEDING AND CURRENT ROW"
        roll.append(f"CASE WHEN count(px) OVER({frame})={w} AND sid-min(sid) OVER({frame})={w-1} THEN avg(px) OVER({frame}) END AS ma{w}")
    con.execute("CREATE TEMP TABLE indicators AS SELECT *, "+",".join(roll)+
       """, CASE WHEN sid-lag(sid) OVER k=1 THEN lag(px) OVER k END AS prior
       FROM bars WINDOW k AS (PARTITION BY ticker ORDER BY sid)""")
    ag=[]
    for w in windows:
        ag += [f"count(i.ma{w}) AS valid{w}",
               f"count(*) FILTER(WHERE i.px>i.ma{w}) AS above{w}"]
    # Membership is the denominator; missing/no-trade/recycled prices are unknown,
    # never dropped from the constituent count. Pre-membership prices may warm MA.
    sql="""SELECT s.date,count(*) AS members,count(i.px) AS quoted,
        count(*) FILTER(WHERE i.px IS NOT NULL AND i.prior IS NOT NULL) AS valid_ad,
        count(*) FILTER(WHERE i.px>i.prior) AS advances,
        count(*) FILTER(WHERE i.px<i.prior) AS declines,
        """+",".join(ag)+"""
        FROM sessions s JOIN membership m ON s.date>=m.start
         AND (m."end" IS NULL OR s.date<m."end")
        LEFT JOIN indicators i ON i.ticker=m.ticker AND i.sid=s.sid
        WHERE s.date>=DATE '2000-01-01' GROUP BY s.date ORDER BY s.date"""
    df=con.execute(sql).df().set_index("date")
    for w in windows:
        df[f"coverage{w}"]=df[f"valid{w}"]/df.members
        df[f"b{w}"]=(df[f"above{w}"]/df[f"valid{w}"]).where(df[f"coverage{w}"]>=COVERAGE)
        df[f"lower{w}"]=df[f"above{w}"]/df.members
        df[f"upper{w}"]=(df[f"above{w}"]+df.members-df[f"valid{w}"])/df.members
    df["coverage_ad"]=df.valid_ad/df.members
    df["ad_net"]=((df.advances-df.declines)/df.valid_ad).where(df.coverage_ad>=COVERAGE)
    df["ad_lower"]=(df.advances-df.declines-df.members+df.valid_ad)/df.members
    df["ad_upper"]=(df.advances-df.declines+df.members-df.valid_ad)/df.members
    spy=con.execute("SELECT date,px FROM bars WHERE ticker='SPY' ORDER BY date").df().set_index("date").px
    if spy.isna().any(): raise ValueError("invalid SPY proxy bars")
    spy_ma=spy.rolling(200,min_periods=200).mean()
    df["spy"]=spy
    df["spy_on"]=(spy>spy_ma).where(spy_ma.notna())
    df["spy_ret20"]=spy.pct_change(20,fill_method=None)
    df["spy_high252"]=(spy>=spy.rolling(252,min_periods=252).max()).where(spy.rolling(252).count()==252)
    df["divergence"]=(df.b50<df.b50.shift(20)).where(df.b50.notna()&df.b50.shift(20).notna())
    for h in (5,20,60):
        df[f"fwd{h}"]=spy.shift(-1-h)/spy.shift(-1)-1
    # Reindex to every proxy session: missing membership dates cannot vanish.
    df=df.reindex(spy.loc[START:END].index)
    return df

def evaluate(df):
    result=[]
    for h in (5,20,60):
        # Fixed session grid, before any filtering; outcome intervals do not overlap.
        sub=df.iloc[::h].copy()
        for w in WINDOWS:
            low=f"lower{w}";high=f"upper{w}"
            # Only robust bins: unknown members may not change the assignment.
            bins=pd.Series(None,index=sub.index,dtype=object)
            ok=sub[f"b{w}"].notna()
            bins.loc[ok & (sub[high]<.4)]="weak"
            bins.loc[ok & (sub[low]>=.4)&(sub[high]<=.6)]="middle"
            bins.loc[ok & (sub[low]>.6)]="strong"
            for regime in (True,False):
                for label in ("weak","middle","strong"):
                    v=sub.loc[(sub.spy_on==regime)&(bins==label),f"fwd{h}"].dropna()
                    result.append(dict(h=h,ma=w,spy_on=regime,bin=label,n=len(v),
                       mean=float(v.mean()) if len(v) else None,
                       median=float(v.median()) if len(v) else None,
                       negative=float((v<0).mean()) if len(v) else None))
    # Descriptive 252-day highs only. Clustered events; not independent inference.
    ev=[]
    for h in (5,20,60):
        for d in (True,False):
            v=df.loc[(df.spy_high252==True)&(df.divergence==d),f"fwd{h}"].dropna()
            ev.append(dict(h=h,divergence=d,n=len(v),mean=float(v.mean()) if len(v) else None,
                           median=float(v.median()) if len(v) else None))
    return {"nonoverlap_fixed_grid":result,"high_events_overlapping_descriptive_only":ev}

def followup(df):
    """SL-02A2: post-A exploratory falsification, fixed before A2 execution.
    Use all 20 grid phases separately (NOT independent replicates). Match weak
    vs strong B50 inside same SPY regime and fixed trailing 20d return bands.
    Weight cells by min group count, require >=3 in each. No threshold search.
    AD-net is separately tested at +/-0.4, and high events de-cluster by 20d.
    """
    x=df.copy()
    x["weak"]=x.b50.notna()&(x.upper50<.4)
    x["strong"]=x.b50.notna()&(x.lower50>.6)
    x["past_band"]=pd.cut(x.spy_ret20,[-np.inf,-.03,.03,np.inf],labels=["down","flat","up"])
    def contrast(v,matched):
        if matched:
            pieces=[]
            for _,g in v.groupby("past_band",observed=True):
                a=g.loc[g.weak,"fwd20"].dropna();b=g.loc[g.strong,"fwd20"].dropna()
                if min(len(a),len(b))>=3:
                    pieces.append((float(a.mean()-b.mean()),min(len(a),len(b))))
            return sum(d*n for d,n in pieces)/sum(n for d,n in pieces) if pieces else None
        a=v.loc[v.weak,"fwd20"].dropna();b=v.loc[v.strong,"fwd20"].dropna()
        return float(a.mean()-b.mean()) if min(len(a),len(b))>=3 else None
    phases=[]
    for phase in range(20):
        sub=x.iloc[phase::20]
        for on in (True,False):
            v=sub.loc[sub.spy_on==on]
            phases.append({"phase":phase,"spy_on":on,
                "weak_n":int(v.loc[v.weak,"fwd20"].count()),
                "strong_n":int(v.loc[v.strong,"fwd20"].count()),
                "raw_diff":contrast(v,False),"matched_diff":contrast(v,True)})
    phase_summary=[]
    for on in (True,False):
        for k in ("raw_diff","matched_diff"):
            a=[p[k] for p in phases if p["spy_on"]==on and p[k] is not None]
            phase_summary.append({"spy_on":on,"method":k,"valid_phases":len(a),
                "positive_phases":sum(z>0 for z in a),
                "median":float(np.median(a)) if a else None,
                "min":float(min(a)) if a else None,"max":float(max(a)) if a else None})
    # Event attribution, overlapping daily observations; NOT inferential sample sizes.
    periods=[]
    for start,end in (("2000","2009"),("2010","2019"),("2020","2025")):
        for on in (True,False):
            v=x.loc[start:end];v=v.loc[v.spy_on==on]
            periods.append({"period":start+"-"+end,"spy_on":on,
                "weak_n":int(v.loc[v.weak,"fwd20"].count()),
                "strong_n":int(v.loc[v.strong,"fwd20"].count()),
                "raw_diff":contrast(v,False),"matched_diff":contrast(v,True)})
    # Same fixed 20-session grid as SL-02A, robust bounds for AD classification.
    ad=[]
    for on in (True,False):
        v=x.iloc[::20];v=v.loc[v.spy_on==on]
        for label,mask in (("broad_selling",v.ad_upper<-.4),("broad_buying",v.ad_lower>.4),
                           ("middle",(v.ad_lower>=-.4)&(v.ad_upper<=.4))):
            a=v.loc[mask&v.ad_net.notna(),"fwd20"].dropna()
            ad.append({"spy_on":on,"group":label,"n":len(a),
                "mean":float(a.mean()) if len(a) else None})
    # Keep only robust divergence classification and at most one event per 20 sessions
    # across both groups. The event calendar is fixed without looking at future returns.
    prev=-20; events=[]
    prevlow=x.lower50.shift(20);prevhigh=x.upper50.shift(20)
    for i in range(len(x)):
        if i-prev<20 or x.spy_high252.iloc[i]!=True or pd.isna(x.b50.iloc[i]) or pd.isna(x.b50.shift(20).iloc[i]):
            continue
        if x.upper50.iloc[i]<prevlow.iloc[i]: label="divergence"
        elif x.lower50.iloc[i]>=prevhigh.iloc[i]: label="no_divergence"
        else: continue
        prev=i
        if pd.notna(x.fwd20.iloc[i]): events.append((label,float(x.fwd20.iloc[i])))
    high=[]
    for label in ("divergence","no_divergence"):
        a=[v for l,v in events if l==label]
        high.append({"group":label,"n":len(a),"mean":float(np.mean(a)) if a else None,
                     "median":float(np.median(a)) if a else None})
    return {"status":"POST_A_EXPLORATORY_FALSIFICATION",
        "phases":phases,"phase_summary":phase_summary,"periods_overlapping":periods,
        "ad_fixed_grid":ad,"high_robust_declustered":high,
        "limits":["Phases share returns; not independent evidence or p-values",
                  "Matching is coarse; no causal or strategy alpha claim",
                  "Post-A hypotheses; all historical observations already seen"]}

def digest(p):
    with open(p,"rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def audit(con):
    qs={
      "price_duplicate":"SELECT count(*) FROM (SELECT ticker,date FROM prices GROUP BY 1,2 HAVING count(*)>1)",
      "price_key_null":"SELECT count(*) FROM prices WHERE ticker IS NULL OR date IS NULL",
      "membership_invalid":"""SELECT count(*) FROM membership WHERE ticker IS NULL OR start IS NULL OR ("end" IS NOT NULL AND "end"<=start)""",
      "membership_overlap":"""SELECT count(*) FROM (SELECT *,max(coalesce("end",DATE '9999-12-31')) OVER(PARTITION BY ticker ORDER BY start,coalesce("end",DATE '9999-12-31') ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prev FROM membership) WHERE start<prev""",
    }
    checks={k:con.execute(q).fetchone()[0] for k,q in qs.items()}
    if any(checks.values()): raise ValueError(str(checks))
    return checks

def run(root,out):
    root=Path(root);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    paths={"prices":root/"data/prices.parquet","membership":root/"data/universe/membership_intervals.parquet",
       "no_trade":root/"data/no_trade_days.csv","recycled":root/"data/recycled_tickers.csv"}
    for k in ("prices","membership"):
        if not paths[k].is_file(): raise FileNotFoundError(paths[k])
    hashes={k:digest(p) for k,p in paths.items() if p.is_file()}
    with duckdb.connect(":memory:") as con:
        con.execute("SET memory_limit='5GB'")
        for k in ("prices","membership"): con.read_parquet(str(paths[k])).create_view(k)
        checks=audit(con)
        for k in ("no_trade","recycled"):
            if paths[k].is_file():
                # Deduplicate sidecars, keep historical identity label as supplied.
                con.read_csv(str(paths[k]),header=True,all_varchar=True).create_view(k+"_raw")
                cols="ticker,CAST(date AS DATE) AS date" if k=="no_trade" else "ticker"
                con.execute(f"CREATE TEMP TABLE {k} AS SELECT DISTINCT {cols} FROM {k}_raw")
            else:
                extra=",date DATE" if k=="no_trade" else ""
                con.execute(f"CREATE TEMP TABLE {k}(ticker VARCHAR{extra})")
        df=features(con)
    if hashes!={k:digest(p) for k,p in paths.items() if p.is_file()}: raise ValueError("inputs changed")
    # Independent XNYS calendar generated with exchange_calendars 4.13.1:
    # SHA256 of newline-separated YYYY-MM-DD dates, no terminal newline.
    # Original R35 fixture has 6540 rows; inception date convention not yet reconciled.
    dates_hash=hashlib.sha256("\n".join(df.index.strftime("%Y-%m-%d")).encode()).hexdigest()
    expected_hash="ae3fb07a65a36e29a107ea14cc8a223a0d307dbfd930675b09904d2467612442"
    if len(df)!=6539 or dates_hash!=expected_hash or df.members.isna().any() or not df.members.between(490,510).all():
        raise ValueError(f"unexpected proxy calendar or universe: {len(df)}, members={df.members.min()}..{df.members.max()}")
    df.to_csv(out/"breadth_daily.csv")
    summary={"status":"EXPLORATORY_SEEN_SAMPLE" if len(hashes)==4 else "DIAGNOSTIC_MISSING_SIDECAR",
       "scope":"Different research mirror, not frozen raw panel; adjusted total-return price breadth; no strategy backtest",
       "input_sha256":hashes,"hard_checks":checks,"sessions":len(df),
       "first":str(df.index.min()),"last":str(df.index.max()),
       "calendar":{"source":"exchange_calendars 4.13.1 XNYS reference date list","sha256":dates_hash,"expected_sha256":expected_hash,"original_fixture_rows":6540},
       "member_min":int(df.members.min()),"member_max":int(df.members.max()),
       "coverage":{c:{"min":float(df[c].min()),"mean":float(df[c].mean()),"below95":int((df[c]<COVERAGE).sum())}
                   for c in ("coverage50","coverage150","coverage200","coverage_ad")},
       "evaluation":evaluate(df),
       "limitations":["SPY date list matches independent XNYS software calendar for analysis interval; pre-2000 warmup and membership knowledge-date not independently certified",
          "Mirror is not the original frozen research panel; no LOCK regime join or stock orders yet",
          "Fixed-grid means descriptive; no multiple-testing or independent OOS claim",
          "Divergence uses valid-member estimate; not yet robust to missing bounds",
          "No-trade sidecar may be absent or incomplete; source tag only partial fallback",
          "No sector/market cap history verified; no current-sector backfill"]}
    (out/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False))
    print(json.dumps(summary,indent=2,allow_nan=False))
    a2=followup(df)
    (out/"followup.json").write_text(json.dumps(a2,indent=2,allow_nan=False))
    print(json.dumps(a2,indent=2,allow_nan=False))

def selftest():
    # A leaves before Jan 5, B joins then. B has pre-membership history.
    # A missing on Jan 4; no accidental rolling across gaps; C no-trade.
    with duckdb.connect(":memory:") as c:
        c.execute("CREATE TABLE prices(ticker VARCHAR,date DATE,adj_close DOUBLE,source VARCHAR)")
        c.execute("CREATE TABLE membership(ticker VARCHAR,start DATE,\"end\" DATE)")
        c.execute("CREATE TABLE no_trade(ticker VARCHAR,date DATE)")
        c.execute("CREATE TABLE recycled(ticker VARCHAR)")
        c.execute("""INSERT INTO prices VALUES
          ('SPY','2000-01-03',100,'x'),('SPY','2000-01-04',101,'x'),('SPY','2000-01-05',102,'x'),('SPY','2000-01-06',103,'x'),
          ('A','2000-01-03',10,'x'),('A','2000-01-05',12,'x'),
          ('B','2000-01-03',20,'x'),('B','2000-01-04',21,'x'),('B','2000-01-05',22,'x'),('B','2000-01-06',23,'x'),
          ('C','2000-01-03',5,'x'),('C','2000-01-04',5,'carried-patch'),('C','2000-01-05',6,'x'),('C','2000-01-06',7,'x')""")
        c.execute("""INSERT INTO membership VALUES ('A','2000-01-03','2000-01-05'),('B','2000-01-05',NULL),('C','2000-01-03',NULL)""")
        assert not any(audit(c).values())
        d=features(c,windows=(2,50,150,200))
        assert list(d.members)==[2,2,2,2]
        assert list(d.valid2)==[0,0,1,2]
        assert list(d.above2)==[0,0,1,2]
        assert list(d.valid_ad)==[0,0,1,2]
        assert d.b2.isna().iloc[2] and d.lower2.iloc[2]==.5 and d.upper2.iloc[2]==1
        assert d.b2.iloc[3]==1
    print("PASS synthetic PIT/missing/MA/advance-decline checks")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root");p.add_argument("--out");p.add_argument("--selftest",action="store_true")
    a=p.parse_args()
    if a.selftest: selftest()
    else: run(a.root,a.out)
