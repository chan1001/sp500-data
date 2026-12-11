"""SL03B1: concentration vs annual ranking age, post-SL03A exploration.
Same 252-day momentum proxy, historical PIT membership. Daily top N (6,10,20,50,
20%) vs previous calendar year-end top N frozen selection. Each observation
equal-weight 20-session endpoint return from T+1 close; NOT buy-and-hold or
daily-rebalanced backtest. Annual list retains departed securities as unknown;
do not require current membership for return. Compare annual/current on same
dates and common fixed denominator; stress missing outcomes 0 or -100% if entry
exists. Leadership measured by fraction still in current top quintile, original
denominator. Normal frozen R3a state, weak/strong B50, fixed 20 phase grids,
SPY 20d return and MA200 distance controls, no parameter search.
"""
import argparse,hashlib,json,base64,gzip
from pathlib import Path
import duckdb,numpy as np,pandas as pd
from pqm_signal_lab_sl02 import audit,digest
from pqm_signal_lab_sl02b import load_bridge

def get_groups(root):
    root=Path(root)
    paths={"prices":root/"data/prices.parquet","membership":root/"data/universe/membership_intervals.parquet",
           "no_trade":root/"data/no_trade_days.csv","recycled":root/"data/recycled_tickers.csv"}
    hashes={k:digest(p) for k,p in paths.items()}
    expected={"prices":"6ef9671e9fed082d9614ffb83fe8696e3b1ce4229b4eeeeeccbba76708a7142e",
    "membership":"bcf51260bc24cba1be9fe436ee86f10867587bdb69ce251f3060d63db64354aa",
    "no_trade":"e6ce9efaeea91b3e3e8198a6a3b20bf56d217e82fe83c83b133fab27492de2f1",
    "recycled":"58cf35bc54c5c7d93c5ea60039965bc4293cf8fdfb29bedef0b8aac369c16375"}
    assert hashes==expected
    with duckdb.connect(":memory:") as c:
        c.execute("SET memory_limit='5GB'")
        for k in ("prices","membership"):c.read_parquet(str(paths[k])).create_view(k)
        audit(c)
        for k in ("no_trade","recycled"):
            c.read_csv(str(paths[k]),header=True,all_varchar=True).create_view(k+"_raw")
            cols="ticker,CAST(date AS DATE) AS date" if k=="no_trade" else "ticker"
            c.execute(f"CREATE TEMP TABLE {k} AS SELECT DISTINCT {cols} FROM {k}_raw")
        c.execute("""CREATE TEMP TABLE sessions AS SELECT date,row_number() OVER(ORDER BY date) sid
          FROM prices WHERE ticker='SPY' AND date<=DATE '2025-12-31'""")
        c.execute("""CREATE TEMP TABLE bars AS SELECT p.ticker,p.date,s.sid,
          CASE WHEN isfinite(p.adj_close) AND p.adj_close>0
          AND coalesce(p.source,'')<>'carried-patch' AND n.ticker IS NULL AND r.ticker IS NULL
          THEN p.adj_close END px
          FROM prices p JOIN sessions s USING(date)
          LEFT JOIN no_trade n ON p.ticker=n.ticker AND p.date=n.date
          LEFT JOIN recycled r ON p.ticker=r.ticker
          WHERE EXISTS(SELECT 1 FROM membership m WHERE m.ticker=p.ticker)""")
        # Exact calendar offsets; no bridging missing days; future used only as outcome.
        c.execute("""CREATE TEMP TABLE scores AS SELECT *,
          CASE WHEN sid-lag(sid,252) OVER w=252 THEN lag(px,252) OVER w END p252,
          CASE WHEN sid-lag(sid,21) OVER w=21 THEN lag(px,21) OVER w END p21,
          CASE WHEN lead(sid,1) OVER w-sid=1 THEN lead(px,1) OVER w END entry,
          CASE WHEN lead(sid,21) OVER w-sid=21 THEN lead(px,21) OVER w END finish
          FROM bars WINDOW w AS(PARTITION BY ticker ORDER BY sid)""")
        c.execute("""CREATE TEMP TABLE pit AS SELECT s.date,s.sid,m.ticker,
          i.px/i.p252-1 score0,i.p21/i.p252-1 score1,
          CASE WHEN i.entry>0 AND i.finish>0 THEN i.finish/i.entry-1 END outcome,
          i.entry,i.finish
          FROM sessions s JOIN membership m ON s.date>=m.start AND (m."end" IS NULL OR s.date<m."end")
          LEFT JOIN scores i ON i.sid=s.sid AND i.ticker=m.ticker
          WHERE s.date>=DATE '1999-12-01'""")

        c.execute("""CREATE TEMP TABLE ranks AS
          WITH pool AS(SELECT *,count(*) OVER(PARTITION BY date) members FROM pit)
          SELECT *,row_number() OVER(PARTITION BY date ORDER BY score0 DESC,ticker) rn,
          count(*) OVER(PARTITION BY date) ranked
          FROM pool WHERE score0 IS NOT NULL AND isfinite(score0)""")
        c.execute("""CREATE TEMP TABLE yearends AS
          SELECT year(date)+1 AS y,max(date) AS anchor FROM sessions
          WHERE date>=DATE '1999-01-01' GROUP BY 1""")
        c.execute("""CREATE TEMP TABLE sizes AS SELECT * FROM (VALUES
          ('top6',6),('top10',10),('top20',20),('top50',50),('quintile',0)) t(group_name,k)""")
        c.execute("""CREATE TEMP TABLE current_groups AS
          SELECT r.date,r.sid,r.ticker,r.ranked,r.members,s.group_name,
            CASE WHEN s.k=0 THEN floor(r.ranked/5) ELSE s.k END AS target_n,
            r.outcome,r.entry,r.finish,1 AS in_index,
            (r.rn<=floor(r.ranked/5))::INT AS leader
          FROM ranks r CROSS JOIN sizes s WHERE r.date>=DATE '2000-01-01'
          AND r.rn<=CASE WHEN s.k=0 THEN floor(r.ranked/5) ELSE s.k END""")
        c.execute("""CREATE TEMP TABLE annual_names AS
          SELECT y.y,y.anchor,r.ticker,r.ranked,r.members,s.group_name,
          CASE WHEN s.k=0 THEN floor(r.ranked/5) ELSE s.k END AS target_n
          FROM yearends y JOIN ranks r ON r.date=y.anchor CROSS JOIN sizes s
          WHERE r.rn<=CASE WHEN s.k=0 THEN floor(r.ranked/5) ELSE s.k END""")
        c.execute("""CREATE TEMP TABLE annual_groups AS
          SELECT t.date,t.sid,a.ticker,a.ranked,a.members,a.group_name,a.target_n,
          CASE WHEN p.entry>0 AND p.finish>0 THEN p.finish/p.entry-1 END outcome,
          p.entry,p.finish,
          CASE WHEN EXISTS(SELECT 1 FROM membership m WHERE m.ticker=a.ticker AND t.date>=m.start AND (m."end" IS NULL OR t.date<m."end")) THEN 1 ELSE 0 END in_index,
          CASE WHEN r.rn<=floor(r.ranked/5) THEN 1 ELSE 0 END leader
          FROM annual_names a JOIN sessions t ON year(t.date)=a.y
          LEFT JOIN scores p ON p.ticker=a.ticker AND p.sid=t.sid
          LEFT JOIN ranks r ON r.ticker=a.ticker AND r.sid=t.sid
          WHERE t.date>=DATE '2000-01-01'""")
        out=[]
        for kind in ("current","annual"):
            q=f"""SELECT date,group_name,max(members) members,max(ranked) ranked,
                max(target_n) target_n,count(*) n,count(outcome) observed,count(entry) entries,
                avg(outcome) observed_mean,avg(coalesce(outcome,0)) zero_missing,
                avg(CASE WHEN entry IS NULL THEN 0 ELSE coalesce(outcome,-1) END) stress_missing,
                avg(leader) leadership,avg(in_index) still_member
                FROM {kind}_groups GROUP BY date,group_name ORDER BY date,group_name"""
            d=c.execute(q).df();d["kind"]=kind;out.append(d)
        anchors=c.execute("""SELECT y,anchor,group_name,count(*) n,max(target_n) target_n,
          max(ranked) ranked,max(members) members FROM annual_names
          WHERE y BETWEEN 2000 AND 2025 GROUP BY ALL ORDER BY y,group_name""").df()
        assert len(anchors)==26*5
        assert (anchors.n==anchors.target_n).all()
        assert (anchors.ranked/anchors.members>=.95).all()
        # Identity and endpoint sanity on actual data; no same-day execution.
        for kind in ("current","annual"):
            assert c.execute(f"SELECT count(*) FROM (SELECT date,group_name,ticker FROM {kind}_groups GROUP BY ALL HAVING count(*)>1)").fetchone()[0]==0
    assert hashes=={k:digest(p) for k,p in paths.items()}
    g=pd.concat(out,ignore_index=True)
    assert (g.n==g.target_n).all()
    assert (g.observed<=g.entries).all()
    assert (g.entries<=g.n).all()
    assert len(g)==6539*5*2
    return g,anchors,hashes

def evaluate(g,bridge,breadth):
    f,meta=load_bridge(bridge)
    b=pd.read_csv(breadth,parse_dates=["date"]).set_index("date")
    assert hashlib.sha256("\n".join(b.index.strftime("%Y-%m-%d")).encode()).hexdigest()=="ae3fb07a65a36e29a107ea14cc8a223a0d307dbfd930675b09904d2467612442"
    x=f.join(b[["b50","upper50","lower50"]],how="left")
    x["normal"]=x.signal.eq(1)&x.execution.eq(1)
    x["regime"]=np.select([x.upper50.lt(.4)&x.b50.notna(),x.lower50.gt(.6)&x.b50.notna()],["weak","strong"],default="other")
    x["spy20"]=x.spy.shift(-21)/x.spy.shift(-1)-1
    x["band20"]=pd.cut(x.spy.pct_change(20,fill_method=None),[-np.inf,-.03,.03,np.inf],labels=False)
    x["banddist"]=pd.cut(x.spy/x.spy_ma200-1,[-np.inf,0,.03,.10,np.inf],labels=False)
    x=x.loc[b.index]
    x["quarter"]=x.index.quarter
    x["year"]=x.index.year
    # Avoid unmatched observation dates; same annual and current rank coverage,
    # same fixed grid and outcome validity across all groups.
    p=g.pivot(index="date",columns=["kind","group_name"])
    p.columns=["_".join(k) for k in p.columns]
    z=x.join(p)
    groups=("top6","top10","top20","top50","quintile")
    z["ok"]=z.normal&z.spy20.notna()
    for k in ("annual","current"):
        for n in groups:
            z["ok"] &= z[f"ranked_{k}_{n}"]/z[f"members_{k}_{n}"]>=.95
    def contrast(v,k,matched=True):
        v=v[v.ok&v.regime.isin(["weak","strong"])].dropna(subset=[k])
        cells=[]
        for a in ([v] if not matched else [d for _,d in v.groupby(["band20","banddist"],dropna=True)]):
            w=a.loc[a.regime.eq("weak"),k];s=a.loc[a.regime.eq("strong"),k]
            if min(len(w),len(s))>=2:cells.append((float(w.mean()-s.mean()),min(len(w),len(s))))
        n=sum(c[1] for c in cells)
        return {"diff":sum(d*w for d,w in cells)/n if n else None,"weight":n}
    def phases(k):
        rows=[contrast(z.iloc[i::20],k) for i in range(20)]
        ds=[r["diff"] for r in rows if r["diff"] is not None]
        return {"median":float(np.median(ds)) if ds else None,"positive":sum(d>0 for d in ds),"n":len(ds),
            "min":min(ds) if ds else None,"max":max(ds) if ds else None,"median_weight":float(np.median([r["weight"] for r in rows]))}
    results=[];periods=[];quarters=[];cov=[];age=[]
    for n in groups:
        for m in ("observed_mean","zero_missing","stress_missing"):
            for k in ("current","annual"):
                z[f"{k}_{n}_{m}"]=z[f"{m}_{k}_{n}"]-z.spy20
            z[f"age_{n}_{m}"]=z[f"{m}_annual_{n}"]-z[f"{m}_current_{n}"]
            for k in ("current","annual","age"):
                col=f"{k}_{n}_{m}"
                results.append({"group":n,"kind":k,"mode":m,**phases(col)})
                if m=="zero_missing":
                    for a,b in (("2000","2009"),("2010","2019"),("2020","2025")):
                        periods.append({"group":n,"kind":k,"period":a+"-"+b,**contrast(z.loc[a:b],col)})
        for q in (1,2,3,4):
            v=z[z.ok&z.quarter.eq(q)]
            quarters.append({"group":n,"quarter":q,"n":len(v),
                "leadership":float(v[f"leadership_annual_{n}"].mean()),
                "still_member":float(v[f"still_member_annual_{n}"].mean()),
                "annual_minus_current_zero":float(v[f"age_{n}_zero_missing"].mean()),
                "annual_minus_current_stress":float(v[f"age_{n}_stress_missing"].mean())})
        for k in ("current","annual"):
            for reg in ("weak","strong"):
                v=z[z.ok&z.regime.eq(reg)]
                cov.append({"group":n,"kind":k,"regime":reg,"days":len(v),
                   "missing":float(1-v[f"observed_{k}_{n}"].sum()/v[f"n_{k}_{n}"].sum()),
                   "entry_missing":float(1-v[f"entries_{k}_{n}"].sum()/v[f"n_{k}_{n}"].sum())})
        # Annual age unconditional by year; overlapping observation returns.
        for y,v in z[z.ok].groupby("year"):
            age.append({"group":n,"year":int(y),"n":len(v),
                "annual_minus_current_zero":float(v[f"age_{n}_zero_missing"].mean())})
    return z,{"status":"EXPLORATORY_SEEN_SAMPLE","matched_phase_summary":results,
      "periods_overlapping":periods,"quarters_overlapping":quarters,"coverage":cov,"age_by_year":age,
      "limits":["Annual ranks are mirror 252-session proxy at previous year-end, not exact frozen PQM annual rank or R3a A3+B3",
        "Equal-weight reset at every observation; no drift, orders, or costs; not an investable backtest",
        "Rank coverage gate based on selection date; missing post-selection prices retained in denominator; stress scenario not settlement",
        "Matched weak vs strong contrast is not causal and phases share observations; quarterly observations overlap",
        "No sector decomposition or actual holdings attribution"]}

def main():
    p=argparse.ArgumentParser();p.add_argument("--root",required=True);p.add_argument("--breadth",required=True);p.add_argument("--bridge",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    g,anchors,h=get_groups(a.root);d,r=evaluate(g,a.bridge,a.breadth)
    r["input_hashes"]=h;r["breadth_sha256"]=digest(Path(a.breadth))
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    g.to_csv(out/"sl03b1_groups.csv",index=False);d.to_csv(out/"sl03b1_daily.csv");anchors.to_csv(out/"sl03b1_annual_anchors.csv",index=False)
    (out/"sl03b1.json").write_text(json.dumps(r,indent=2,allow_nan=False))
    raw=(out/"sl03b1.json").read_bytes();enc=base64.b64encode(gzip.compress(raw,mtime=0)).decode()
    brief={k:v for k,v in r.items() if k!="age_by_year"}
    print("SL03B1_RESULT "+json.dumps(brief,separators=(",",":"),allow_nan=False))
    print("SL03B1_META "+json.dumps({"raw_sha256":hashlib.sha256(raw).hexdigest(),"chars":len(enc)}))
    for i in range(0,len(enc),3000):print("SL03B1_DATA "+str(i//3000)+" "+enc[i:i+3000])
if __name__=="__main__":main()
