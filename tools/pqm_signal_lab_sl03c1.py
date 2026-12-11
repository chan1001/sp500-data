"""SL03C1: post-B2 exploratory security-level leadership loss.
Exact frozen T+1 requested names; T-close information only.
Primary signals fixed before run: rank outside top quintile; relative 20d
return<0; relative 60d return<0; both 20d and 60d relative return<0.
Daily MA150 and last calendar month-end MA150 (proxy for frozen stock overlay)
controls. Primary compare weak vs nonweak within same date and same daily
MA150 distance bands [0,.05,.15,inf] above MA150, and same month-end side.
Fixed 20 nonoverlap date grids; each eligible date weighted equally.
Future returns T+1 close to T+21 (primary) or T+61 close (secondary).
No trades, no threshold search, missing endpoints 0/-100% if entry exists.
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
          CASE WHEN sid-lag(sid,20) OVER w=20 THEN lag(px,20) OVER w END p20,
          CASE WHEN sid-lag(sid,60) OVER w=60 THEN lag(px,60) OVER w END p60,
          CASE WHEN count(px) OVER m=150 AND sid-min(sid) OVER m=149 THEN avg(px) OVER m END ma150,
          CASE WHEN lead(sid,61) OVER w-sid=61 THEN lead(px,61) OVER w END finish60,
          CASE WHEN lead(sid,1) OVER w-sid=1 THEN lead(px,1) OVER w END entry,
          CASE WHEN lead(sid,21) OVER w-sid=21 THEN lead(px,21) OVER w END finish
          FROM bars WINDOW w AS(PARTITION BY ticker ORDER BY sid), m AS(PARTITION BY ticker ORDER BY sid ROWS BETWEEN 149 PRECEDING AND CURRENT ROW)""")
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
        # Last completed month-end as of T, including T if it is month-end.
        c.execute("""CREATE TEMP TABLE months AS SELECT max(sid) AS sid FROM sessions
          GROUP BY year(date),month(date)""")
        c.execute("""CREATE TEMP TABLE calendar AS SELECT date,sid,
          max(CASE WHEN sid IN (SELECT sid FROM months) THEN sid END)
          OVER(ORDER BY sid ROWS UNBOUNDED PRECEDING) month_sid FROM sessions""")
        a=c.execute("""SELECT t.date,t.ticker,t.w,s.sid,r.rn,r.ranked,r.members,
          p.px,p.ma150,p.p20,p.p60,p.entry,p.finish,p.finish60,
          q.px AS month_px,q.ma150 AS month_ma150
          FROM targets t JOIN calendar s ON t.date=s.date
          LEFT JOIN scores p ON p.ticker=t.ticker AND p.sid=s.sid
          LEFT JOIN ranks r ON r.ticker=t.ticker AND r.sid=s.sid
          LEFT JOIN scores q ON q.ticker=t.ticker AND q.sid=s.month_sid
          ORDER BY t.date,t.ticker""").df()
    assert len(a)==len(targets) and not a.duplicated(["date","ticker"]).any()
    assert hashes=={k:digest(p) for k,p in paths.items()}
    return a,hashes

from pqm_signal_lab_sl03b2 import decode_targets
SIGNALS=("rank_lost","rs20_lost","rs60_lost","both_lost")
def evaluate(a,bridge):
    f,_=load_bridge(bridge)
    x=f.copy()
    x["normal"]=x.signal.eq(1)&x.execution.eq(1)
    x["spy20"]=x.spy.pct_change(20,fill_method=None)
    x["spy60"]=x.spy.pct_change(60,fill_method=None)
    x["f20"]=x.spy.shift(-21)/x.spy.shift(-1)-1
    x["f60"]=x.spy.shift(-61)/x.spy.shift(-1)-1
    x["phase"]=np.arange(len(x))-1
    z=a.merge(x[["normal","spy20","spy60","f20","f60","phase"]],left_on="date",right_index=True,validate="many_to_one")
    z=z[z.normal&z.date.ge("2000-01-01")].copy()
    z["distance"]=z.px/z.ma150-1
    z["month_side"]=np.where(z.month_px.notna()&z.month_ma150.notna(),np.where(z.month_px>z.month_ma150,1,0),np.nan)
    z["distance_band"]=pd.cut(z.distance,[0,.05,.15,np.inf],include_lowest=False,labels=False)
    z["rs20"]=(z.px/z.p20-1)-z.spy20
    z["rs60"]=(z.px/z.p60-1)-z.spy60
    # DuckDB nullable integer ranks must become float NaN before NumPy comparisons.
    for k in ("rn","ranked","members"):
        z[k]=z[k].astype("float64")
    z["rank_lost"]=np.where(z.rn.notna()&(z.ranked/z.members>=.95),np.where(z.rn>np.floor(z.ranked/5),1.,0.),np.nan)
    assert z.loc[z.rn.isna(),"rank_lost"].isna().all()
    for n in (20,60):
        z[f"rs{n}_lost"]=np.where(z[f"rs{n}"].notna(),np.where(z[f"rs{n}"]<0,1.,0.),np.nan)
    z["both_lost"]=np.where(z.rs20.notna()&z.rs60.notna(),((z.rs20<0)&(z.rs60<0)).astype(float),np.nan)
    for h,end in ((20,"finish"),(60,"finish60")):
        z[f"r{h}"]=z[end]/z.entry-1
        z[f"zero{h}"]=z[f"r{h}"].fillna(0)
        z[f"stress{h}"]=np.where(z.entry.notna(),z[f"r{h}"].fillna(-1),0.)
    # Predefined sample: same market date, above daily MA150, month-end proxy known.
    base=z[z.distance.gt(0)&z.month_side.notna()].copy()
    def daily(signal,h,mode,matched):
        v=base[base[signal].notna()&base[f"f{h}"].notna()].copy()
        ret=f"{mode}{h}" if mode!="observed" else f"r{h}"
        if mode=="observed":v=v[v[ret].notna()]
        keys=["date"]+(["distance_band","month_side"] if matched else [])
        # Within date/MA bands, compare weak vs strong; weight cells by minimum arms.
        v["weak_r"]=v[ret].where(v[signal].eq(1))
        v["strong_r"]=v[ret].where(v[signal].eq(0))
        g=v.groupby(keys,observed=True).agg(weak=("weak_r","mean"),strong=("strong_r","mean"),nw=("weak_r","count"),ns=("strong_r","count")).reset_index()
        g=g[(g.nw>0)&(g.ns>0)].copy()
        g["weight"]=g[["nw","ns"]].min(axis=1)
        g["diff"]=(g.weak-g.strong)*g.weight
        d=g.groupby("date").agg(diff=("diff","sum"),weight=("weight","sum"),nw=("nw","sum"),ns=("ns","sum"))
        d["diff"]/=d.weight
        d["phase"]=x.phase.reindex(d.index)
        return d
    rows=[];periods=[];loo=[];coverage=[];eventdata=[]
    for signal in SIGNALS:
        v=base[base[signal].notna()&base.f20.notna()]
        coverage.append({"signal":signal,"eligible_rows":len(v),"weak_rows":int(v[signal].sum()),
          "weak_missing":float(v.loc[v[signal].eq(1),"r20"].isna().mean()),"strong_missing":float(v.loc[v[signal].eq(0),"r20"].isna().mean())})
        for h in (20,60):
            for mode in ("observed","zero","stress"):
                for matched in (False,True):
                    # Keep 60d fixed non-overlap grid separate (60 phases).
                    d=daily(signal,h,mode,matched)
                    phases=[d.loc[d.phase%h==i,"diff"] for i in range(h)]
                    ds=[float(p.mean()) for p in phases if len(p)>=5]
                    row={"signal":signal,"h":h,"mode":mode,"matched":matched,"days":len(d),
                      "valid_phases":len(ds),"negative":sum(k<0 for k in ds),"median":float(np.median(ds)) if ds else None,
                      "min":min(ds) if ds else None,"max":max(ds) if ds else None,
                      "median_phase_n":float(np.median([len(p) for p in phases]))}
                    rows.append(row)
                    if h==20 and mode=="zero" and matched:
                        d=d.copy();d["signal"]=signal;eventdata.append(d)
                        for a,b in (("2000","2009"),("2010","2019"),("2020","2025")):
                            p=d.loc[a:b,"diff"]
                            periods.append({"signal":signal,"period":a+"-"+b,"days":len(p),"mean":float(p.mean()) if len(p) else None})
                        for y in range(2000,2026):
                            p=d[d.index.year!=y]
                            vals=[float(q.mean()) for i in range(20) if len(q:=p.loc[p.phase%20==i,"diff"])>=5]
                            loo.append({"signal":signal,"excluded_year":y,"median":float(np.median(vals)) if vals else None})
    return z,pd.concat(eventdata),{"status":"EXPLORATORY_SEEN_SAMPLE","coverage":coverage,"phase_summary":rows,"periods_overlapping":periods,"leave_one_year":loo,
      "normal_target_rows":len(z),"above_ma150_rows":len(base),
      "limits":["Signals tested after SL03B; historical seen sample; phases share history","Same-date and MA150 matching; no independent sector or volatility controls",
       "MA150 month-end proxy from later price mirror, not original frozen stock factor; exact overlay identity not certified",
       "Only positive requested names, not actual holdings; no order simulation, costs or cash accounting",
       "Missing price sensitivities not legal settlement; complete observed mode may be selection-biased",
       "Rank unavailable is unknown, never classified as lost; forward endpoints only used for outcomes"]}

def main():
    p=argparse.ArgumentParser();p.add_argument("--root",required=True);p.add_argument("--bridge",required=True);p.add_argument("--targets",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    t,m=decode_targets(a.targets,a.bridge)
    g,h=get_groups(a.root,t);z,d,r=evaluate(g,a.bridge)
    r["input_hashes"]=h;r["target_meta"]=m
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    z.to_csv(out/"sl03c1_security_daily.csv",index=False);d.to_csv(out/"sl03c1_matched_daily.csv")
    (out/"sl03c1.json").write_text(json.dumps(r,indent=2,allow_nan=False))
    print("SL03C1_RESULT "+json.dumps(r,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
