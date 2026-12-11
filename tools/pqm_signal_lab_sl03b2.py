"""SL03B2 frozen requested targets vs current rank, post-B1 exploration.
T-close frozen target for T+1, compare same number of names, equal weights,
then exact requested stock weights normalized to one. Outcomes T+1 to T+21
close on same historical mirror. Not actual holdings or new trade backtest.
Compare current top N, frozen equal, frozen requested-weight normalized,
and observed LOCK NAV separately. Missing quote stresses as B1. Leadership
is fraction of original requested names in current top quintile; report rank
coverage. Same R3a state and 20-day phases; matched SPY return/distance controls.
"""
import argparse,hashlib,json,base64,gzip
from pathlib import Path
import duckdb,numpy as np,pandas as pd
from pqm_signal_lab_sl02 import audit,digest
from pqm_signal_lab_sl02b import load_bridge

def get_groups(root,targets):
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

        c.register("targets_input",targets)
        c.execute("""CREATE TEMP TABLE targets AS SELECT CAST(date AS DATE) date,ticker,w FROM targets_input""")
        assert c.execute("SELECT count(*) FROM (SELECT date,ticker FROM targets GROUP BY ALL HAVING count(*)>1)").fetchone()[0]==0
        c.execute("""CREATE TEMP TABLE chosen AS SELECT t.date,t.ticker,t.w,
          CASE WHEN p.entry>0 AND p.finish>0 THEN p.finish/p.entry-1 END outcome,p.entry,
          CASE WHEN r.rn<=floor(r.ranked/5) THEN 1 ELSE 0 END leader,
          CASE WHEN r.rn IS NOT NULL THEN 1 ELSE 0 END rank_available,
          CASE WHEN EXISTS(SELECT 1 FROM membership m WHERE m.ticker=t.ticker AND t.date>=m.start AND (m."end" IS NULL OR t.date<m."end")) THEN 1 ELSE 0 END still_member
          FROM targets t JOIN sessions s ON t.date=s.date
          LEFT JOIN scores p ON p.ticker=t.ticker AND p.sid=s.sid
          LEFT JOIN ranks r ON r.ticker=t.ticker AND r.sid=s.sid""")
        assert c.execute("SELECT count(*) FROM chosen").fetchone()[0]==len(targets)
        unknown=c.execute("""SELECT DISTINCT t.ticker FROM targets t
          WHERE NOT EXISTS (SELECT 1 FROM prices p WHERE p.ticker=t.ticker) ORDER BY 1""").fetchall()
        a=c.execute("""SELECT date,count(*) n,sum(w) exposure,count(outcome) observed,count(entry) entries,
          avg(leader) leadership,avg(rank_available) rank_available,avg(still_member) still_member,
          avg(outcome) frozen_observed,
          avg(coalesce(outcome,0)) frozen_zero,
          avg(CASE WHEN entry IS NULL THEN 0 ELSE coalesce(outcome,-1) END) frozen_stress,
          sum(w*outcome)/nullif(sum(w) FILTER(WHERE outcome IS NOT NULL),0) weighted_observed,
          sum(w*coalesce(outcome,0))/sum(w) weighted_zero,
          sum(w*CASE WHEN entry IS NULL THEN 0 ELSE coalesce(outcome,-1) END)/sum(w) weighted_stress
          FROM chosen GROUP BY date ORDER BY date""").df()
        c.register("counts",a[["date","n"]])
        q=c.execute("""SELECT r.date,count(*) fresh_n,max(r.members) members,max(r.ranked) ranked,
          count(outcome) fresh_observed_n,count(entry) fresh_entries,
          avg(outcome) fresh_observed,avg(coalesce(outcome,0)) fresh_zero,
          avg(CASE WHEN entry IS NULL THEN 0 ELSE coalesce(outcome,-1) END) fresh_stress
          FROM ranks r JOIN counts a ON r.date=a.date AND r.rn<=a.n
          GROUP BY r.date ORDER BY r.date""").df()
    assert hashes=={k:digest(p) for k,p in paths.items()}
    out=a.merge(q,on="date",how="left",validate="one_to_one")
    assert (out.n==out.fresh_n).all()
    return out,hashes,[r[0] for r in unknown]

def decode_targets(path,bridge):
    j=json.loads(Path(path).read_text());m=j["summary"];enc=j["base64"]
    assert len(enc)==m["chars"]
    gz=base64.b64decode(enc,validate=True)
    assert hashlib.sha256(gz).hexdigest()==m["gzip_sha256"]
    raw=gzip.decompress(gz);assert hashlib.sha256(raw).hexdigest()==m["raw_sha256"]
    p=json.loads(raw);assert p["fixture_sha256"]=="6972c4e32cc0e7fb7af42d5f2649b4872d02edc74783169de11e62e81567a406"
    assert p["source_commit"]==j["export_commit"]
    f,_=load_bridge(bridge)
    dates=f.index.strftime("%Y-%m-%d").tolist()
    assert len(p["rows"])==len(dates)-1==m["rows"]
    flat=[]
    for i,(date,ex,items) in enumerate(p["rows"]):
        assert (date,ex)==(dates[i],dates[i+1])
        assert len(items)==len(set(k for k,w in items))<=6
        assert all(np.isfinite(w) and w>0 for k,w in items)
        assert np.isclose(sum(w for k,w in items),float(f.lock_target_exposure.iloc[i+1]),atol=1e-12,rtol=0)
        flat.extend((date,k,w) for k,w in items)
    return pd.DataFrame(flat,columns=["date","ticker","w"]),m

def evaluate(g,bridge,breadth):
    f,meta=load_bridge(bridge)
    b=pd.read_csv(breadth,parse_dates=["date"]).set_index("date")
    assert hashlib.sha256("\n".join(b.index.strftime("%Y-%m-%d")).encode()).hexdigest()=="ae3fb07a65a36e29a107ea14cc8a223a0d307dbfd930675b09904d2467612442"
    x=f.join(b[["b50","upper50","lower50"]],how="left")
    x["normal"]=x.signal.eq(1)&x.execution.eq(1)
    x["regime"]=np.select([x.upper50.lt(.4)&x.b50.notna(),x.lower50.gt(.6)&x.b50.notna()],["weak","strong"],default="other")
    x["spy20"]=x.spy.shift(-21)/x.spy.shift(-1)-1
    x["lock20"]=x.lock_nav.shift(-21)/x.lock_nav.shift(-1)-1
    x["band20"]=pd.cut(x.spy.pct_change(20,fill_method=None),[-np.inf,-.03,.03,np.inf],labels=False)
    x["banddist"]=pd.cut(x.spy/x.spy_ma200-1,[-np.inf,0,.03,.10,np.inf],labels=False)
    z=x.loc[b.index].join(g.set_index("date"))
    z["ok"]=z.normal&z.spy20.notna()&z.n.notna()&(z.ranked/z.members>=.95)
    z["complete"]=z.observed.eq(z.n)&z.fresh_observed_n.eq(z.n)
    z["quarter"]=z.index.quarter
    for mode in ("observed","zero","stress"):
        z[f"age_{mode}"]=z[f"frozen_{mode}"]-z[f"fresh_{mode}"]
        z[f"weights_{mode}"]=z[f"weighted_{mode}"]-z[f"frozen_{mode}"]
        for kind in ("fresh","frozen","weighted"):
            z[f"{kind}_excess_{mode}"]=z[f"{kind}_{mode}"]-z.spy20
    z["lock_excess"]=z.lock20-z.spy20
    def contrast(v,k,complete=False):
        v=v[v.ok&v.regime.isin(["weak","strong"])].dropna(subset=[k])
        if complete:v=v[v.complete]
        cells=[]
        for _,a in v.groupby(["band20","banddist"],dropna=True):
            w=a.loc[a.regime.eq("weak"),k];s=a.loc[a.regime.eq("strong"),k]
            if min(len(w),len(s))>=2:cells.append((float(w.mean()-s.mean()),min(len(w),len(s))))
        n=sum(c[1] for c in cells)
        return {"diff":sum(d*w for d,w in cells)/n if n else None,"weight":n}
    def phases(k,complete=False):
        rs=[contrast(z.iloc[i::20],k,complete) for i in range(20)]
        ds=[a["diff"] for a in rs if a["diff"] is not None]
        return {"median":float(np.median(ds)) if ds else None,"positive":sum(d>0 for d in ds),"n":len(ds),
            "min":min(ds) if ds else None,"max":max(ds) if ds else None,"median_weight":float(np.median([a["weight"] for a in rs]))}
    phase=[];periods=[];quarters=[];coverage=[];year_rows=[]
    for mode in ("observed","zero","stress"):
        for key in ("fresh_excess","frozen_excess","weighted_excess","age","weights"):
            k=f"{key}_{mode}"
            phase.append({"key":k,"sample":"all",**phases(k)})
            if mode=="zero":
                phase.append({"key":k,"sample":"complete",**phases(k,True)})
                for a,b in (("2000","2009"),("2010","2019"),("2020","2025")):
                    periods.append({"key":k,"period":a+"-"+b,**contrast(z.loc[a:b],k)})
    phase.append({"key":"lock_excess","sample":"all",**phases("lock_excess")})
    for q in range(1,5):
        v=z[z.ok&z.quarter.eq(q)]
        quarters.append({"q":q,"n":len(v),"leadership":float(v.leadership.mean()),"rank_available":float(v.rank_available.mean()),
            "still_member":float(v.still_member.mean()),"age_zero":float(v.age_zero.mean()),"age_stress":float(v.age_stress.mean()),
            "age_complete":float(v.loc[v.complete,"age_zero"].mean()),"complete_days":int(v.complete.sum()),
            "weights_zero":float(v.weights_zero.mean()),"mean_n":float(v.n.mean())})
    for reg in ("weak","strong","other"):
        v=z[z.ok&z.regime.eq(reg)]
        coverage.append({"regime":reg,"days":len(v),"complete_days":int(v.complete.sum()),
            "frozen_endpoint_missing":float(1-v.observed.sum()/v.n.sum()),
            "frozen_entry_missing":float(1-v.entries.sum()/v.n.sum()),
            "fresh_endpoint_missing":float(1-v.fresh_observed_n.sum()/v.n.sum()),
            "mean_exposure":float(v.exposure.mean())})
    for y,v in z[z.ok].groupby(z[z.ok].index.year):
        v=v[v.quarter.eq(4)]
        if len(v):
            year_rows.append({"year":int(y),"days":len(v),"age_zero":float(v.age_zero.mean()),"age_stress":float(v.age_stress.mean()),
                "complete_days":int(v.complete.sum()),"age_complete":float(v.loc[v.complete,"age_zero"].mean()) if v.complete.any() else None})
    return z,{"status":"EXPLORATORY_SEEN_SAMPLE","phase_summary":phase,"periods_overlapping":periods,"quarters_overlapping":quarters,"coverage":coverage,"q4_by_year":year_rows,
        "limits":["Frozen requested stock targets, normalized to 100% for cross-section comparison; not actual holdings or exposure",
        "Current same-N top rank differs in industry constraint as well as age; cannot uniquely attribute age vs diversification",
        "Forward security outcomes from later verified mirror; stock-level equality to original panel not certified",
        "Matched phases correlated; no causal or independent OOS inference; missing-price scenarios not legal settlement",
        "20-session equal-weight/target-weight snapshot returns not tradeable NAV; no transaction costs or drift"]}

def main():
    p=argparse.ArgumentParser();p.add_argument("--root",required=True);p.add_argument("--breadth",required=True);p.add_argument("--bridge",required=True);p.add_argument("--targets",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    t,m=decode_targets(a.targets,a.bridge)
    g,h,unknown=get_groups(a.root,t);d,r=evaluate(g,a.bridge,a.breadth)
    r["input_hashes"]=h;r["target_meta"]=m;r["breadth_sha256"]=digest(Path(a.breadth));r["unknown_mirror_symbols"]=unknown
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    d.to_csv(out/"sl03b2_daily.csv");g.to_csv(out/"sl03b2_groups.csv",index=False)
    raw=json.dumps(r,indent=2,allow_nan=False);(out/"sl03b2.json").write_text(raw)
    print("SL03B2_RESULT "+json.dumps(r,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
