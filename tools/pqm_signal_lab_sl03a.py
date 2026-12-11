"""SL03A: momentum leadership vs market breadth, post-SL02 hypothesis.
Rank historical S&P500 members at T by 252-session adjusted return (12-0 proxy)
and 252-to-21 session return (12-1 proxy), top and bottom quintiles. T+1 close
to T+21 close. Membership at T, not endpoint. Missing future endpoints remain
in original denominator; observed and fixed 0/-100% recovery sensitivities,
not legal proceeds nor hard bounds. No trading/backtest or threshold optimization.
Primary: normal frozen R3a signal AND execution; weak B50 upper<.4 vs strong
lower>.6. Compare winner-minus-loser spread and winner-minus-SPY; 20 offsets,
match SPY past20 bands +/-3% and distance MA200 (0,3%,10%). Descriptive only.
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
          WHERE s.date>=DATE '2000-01-01'""")
        out=[]
        for key in ("score0","score1"):
            # Both variants require today's valid bar, even when skipping last month.
            q=f"""WITH pool AS (SELECT *,count(*) OVER(PARTITION BY date) members FROM pit),
              valid AS (SELECT *,row_number() OVER(PARTITION BY date ORDER BY {key},ticker) rn,
                 count(*) OVER(PARTITION BY date) n FROM pool
                 WHERE {key} IS NOT NULL AND isfinite({key}) AND score0 IS NOT NULL),
              tagged AS (SELECT *,CASE WHEN rn<=floor(n/5) THEN 'loser'
                WHEN rn>n-floor(n/5) THEN 'winner' ELSE 'middle' END grp FROM valid)
              SELECT date,grp,max(members) members,max(n) ranked,count(*) n,
                count(outcome) observed,count(entry) entry_quotes,count(finish) exit_quotes,
                avg(outcome) observed_mean,avg(coalesce(outcome,0)) zero_missing,
                avg(CASE WHEN entry IS NULL THEN 0 ELSE coalesce(outcome,-1) END) stress_missing
              FROM tagged WHERE grp<>'middle' GROUP BY date,grp ORDER BY date,grp"""
            d=c.execute(q).df();d["variant"]=key;out.append(d)
    assert hashes=={k:digest(p) for k,p in paths.items()}
    return pd.concat(out,ignore_index=True),hashes

def evaluate(groups,bridge,breadth):
    f,meta=load_bridge(bridge)
    b=pd.read_csv(breadth,parse_dates=["date"]).set_index("date")
    assert hashlib.sha256("\n".join(b.index.strftime("%Y-%m-%d")).encode()).hexdigest()=="ae3fb07a65a36e29a107ea14cc8a223a0d307dbfd930675b09904d2467612442"
    x=f.join(b[["b50","upper50","lower50"]],how="left")
    x["normal"]=x.signal.eq(1)&x.execution.eq(1)
    x["regime"]=np.select([x.upper50.lt(.4)&x.b50.notna(),x.lower50.gt(.6)&x.b50.notna()],["weak","strong"],default="other")
    x["spy20"]=x.spy.shift(-21)/x.spy.shift(-1)-1
    x["ret20"]=x.spy.pct_change(20,fill_method=None)
    x["distance"]=x.spy/x.spy_ma200-1
    x["band20"]=pd.cut(x.ret20,[-np.inf,-.03,.03,np.inf],labels=False)
    x["banddist"]=pd.cut(x.distance,[-np.inf,0,.03,.10,np.inf],labels=False)
    x=x.loc[b.index]
    assert len(x)==6539
    summaries=[];periods=[];coverage=[];daily=[]
    def contrast(v,k,keys):
        z=v[v.normal&v.regime.isin(["weak","strong"])&v.rank_ok].dropna(subset=[k])
        groups=[z] if not keys else [g for _,g in z.groupby(keys,dropna=True)]
        cells=[]
        for g in groups:
            a=g.loc[g.regime=="weak",k];s=g.loc[g.regime=="strong",k]
            if min(len(a),len(s))>=2:cells.append((float(a.mean()-s.mean()),min(len(a),len(s))))
        n=sum(w for _,w in cells)
        return {"diff":sum(d*w for d,w in cells)/n if n else None,"weight":n,
          "weak_n":int((z.regime=="weak").sum()),"strong_n":int((z.regime=="strong").sum())}
    for variant,g in groups.groupby("variant"):
        q=g.pivot(index="date",columns="grp",values=["members","ranked","n","observed","entry_quotes","exit_quotes","observed_mean","zero_missing","stress_missing"])
        q.columns=["_".join(k) for k in q.columns]
        z=x.join(q)
        z["rank_ok"]=(z.ranked_winner/z.members_winner>=.95)&z.spy20.notna()
        for mode in ("observed_mean","zero_missing","stress_missing"):
            z["spread_"+mode]=z[mode+"_winner"]-z[mode+"_loser"]
            z["winner_excess_"+mode]=z[mode+"_winner"]-z.spy20
        z["variant"]=variant;daily.append(z)
        good=z[z.rank_ok]
        for regime in ("weak","strong"):
            v=good[good.normal&good.regime.eq(regime)]
            row={"variant":variant,"regime":regime,"days":len(v)}
            for arm in ("winner","loser"):
                row[arm+"_endpoint_missing"]=float(1-v["observed_"+arm].sum()/v["n_"+arm].sum())
                row[arm+"_entry_missing"]=float(1-v["entry_quotes_"+arm].sum()/v["n_"+arm].sum())
                row[arm+"_observed_mean"]=float(v["observed_mean_"+arm].mean())
            coverage.append(row)
        for k in ("spread_observed_mean","spread_zero_missing","spread_stress_missing","winner_excess_observed_mean","winner_excess_stress_missing"):
            for method,keys in (("raw",[]),("matched",["band20","banddist"])):
                rs=[contrast(z.iloc[i::20],k,keys) for i in range(20)]
                a=[r["diff"] for r in rs if r["diff"] is not None]
                summaries.append({"variant":variant,"outcome":k,"method":method,"valid_phases":len(a),
                    "negative":sum(d<0 for d in a),"median":float(np.median(a)) if a else None,
                    "min":min(a) if a else None,"max":max(a) if a else None,
                    "median_weight":float(np.median([r["weight"] for r in rs]))})
            for a,b in (("2000","2009"),("2010","2019"),("2020","2025")):
                periods.append({"variant":variant,"outcome":k,"period":a+"-"+b,**contrast(z.loc[a:b],k,["band20","banddist"])})
    return pd.concat(daily),{"status":"EXPLORATORY_SEEN_SAMPLE","coverage":coverage,"phase_summary":summaries,"periods_overlapping":periods,
        "limits":["252-session rank is daily proxy, not frozen annual selection","Missing outcome stresses are scenario assumptions; unbounded upside and legal merger proceeds unknown",
        "No trades, no shorting, no costs, no investable return claim; winner-minus-loser is descriptive","All history seen; phase grids correlated; matching coarse",
        "Daily equal-weight constituent outcomes do not represent actual LOCK holdings; no PIT sector controls"]}

def main():
    p=argparse.ArgumentParser();p.add_argument("--root",required=True);p.add_argument("--breadth",required=True);p.add_argument("--bridge",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    g,h=get_groups(a.root);d,r=evaluate(g,a.bridge,a.breadth)
    r["input_hashes"]=h;r["breadth_sha256"]=digest(Path(a.breadth))
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    g.to_csv(out/"sl03a_groups.csv",index=False);d.to_csv(out/"sl03a_daily.csv")
    raw=json.dumps(r,indent=2,allow_nan=False);(out/"sl03a.json").write_text(raw)
    print("SL03A_RESULT "+json.dumps(r,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
