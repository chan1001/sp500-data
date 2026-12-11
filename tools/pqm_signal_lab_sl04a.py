"""SL04A: path quality and market-adjusted momentum, post-SL03 exploration.
Fixed 252-session return window, monthly signal dates (incl prior 1999 year-end).
T+1 close to next 1/3/12 month signal's T+1 close. At T PIT constituents only.
Primary high-momentum universe top quintile, divided into four 5%-rank bands.
Compare best/worst factor thirds inside each band; extra volatility split.
Annual top6 experiment: select best factor six within top30 raw on common
factor-eligible universe, compare raw six and equal-weight top30 expectation.
All outcomes are snapshots, not trading NAV; no parameter optimization.
"""
import argparse,json,hashlib
from pathlib import Path
import duckdb,numpy as np,pandas as pd
from pqm_signal_lab_sl02 import audit,digest
FACTORS=("id","jump","trend","risk_adj","resid")
EXPECTED={"prices":"6ef9671e9fed082d9614ffb83fe8696e3b1ce4229b4eeeeeccbba76708a7142e",
"membership":"bcf51260bc24cba1be9fe436ee86f10867587bdb69ce251f3060d63db64354aa",
"no_trade":"e6ce9efaeea91b3e3e8198a6a3b20bf56d217e82fe83c83b133fab27492de2f1",
"recycled":"58cf35bc54c5c7d93c5ea60039965bc4293cf8fdfb29bedef0b8aac369c16375"}

def scores(p,market,prior=None,prior_market=None):
    # complete 253 closes, 252 log returns, no imputation.
    r=np.diff(np.log(p),axis=0);m=np.diff(np.log(market))
    total=r.sum(axis=0);vol=r.std(axis=0,ddof=1)
    pos=np.maximum(r,0);psum=pos.sum(axis=0)
    idv=(r>0).mean(axis=0)-(r<0).mean(axis=0)
    jump=-np.divide(np.partition(pos,-5,axis=0)[-5:].sum(axis=0),psum,out=np.full(len(total),np.nan),where=psum>0)
    logp=np.log(p);yc=logp-logp.mean(axis=0);tc=np.arange(len(p),dtype=float);tc-=tc.mean()
    denom=(tc@tc)*np.sum(yc*yc,axis=0);num=tc@yc
    trend=np.sign(num)*np.divide(num*num,denom,out=np.full(len(total),np.nan),where=denom>0)
    risk=np.divide(total,vol*np.sqrt(252),out=np.full(len(total),np.nan),where=vol>1e-10)
    resid=np.full(len(total),np.nan)
    if prior is not None:
        # Beta estimated in the preceding, disjoint 252-return window.
        # Market-adjusted log return, standardized by formation residual vol.
        pr=np.diff(np.log(prior),axis=0);pm=np.diff(np.log(prior_market));pm-=pm.mean()
        beta=(pm@pr)/(pm@pm)
        e=r-m[:,None]*beta
        sd=e.std(axis=0,ddof=1)
        resid=np.divide(e.sum(axis=0),sd*np.sqrt(252),out=np.full(len(total),np.nan),where=sd>1e-10)
    return {"raw":total,"vol":vol,"id":idv,"jump":jump,"trend":trend,"risk_adj":risk,"resid":resid}

def selftest():
    rng=np.random.default_rng(4)
    a=np.exp(np.arange(253)*.001+np.sin(np.arange(253)*np.pi/2)*.0001)
    b=np.ones(253);b[126:]=a[-1]
    c=np.exp(np.cumsum(np.r_[0,rng.normal(0,.01,252)]))
    z=scores(np.column_stack([a,b]),c)
    assert np.allclose(z["raw"][0],z["raw"][1])
    for k in ("id","jump","trend","risk_adj"):assert z[k][0]>z[k][1],k
    pr=np.exp(np.cumsum(np.r_[0,rng.normal(0,.01,252)]))
    pm=np.exp(np.cumsum(np.r_[0,rng.normal(0,.01,252)]))
    q=scores(np.column_stack([c**2, c**2*np.exp(np.arange(253)*.0003)]),c,np.column_stack([pm**2,pm**2]),pm)
    # Perfect market clone has effectively zero residual volatility; real data
    # degenerate residuals separately excluded by finite/vol guards below.
    assert np.isnan(q["resid"]).all()
    np.testing.assert_allclose(np.diff(np.log(pm**2)),2*np.diff(np.log(pm)),atol=1e-12)
    print("PASS synthetic equal-return path quality")

def load(root):
    root=Path(root)
    paths={"prices":root/"data/prices.parquet","membership":root/"data/universe/membership_intervals.parquet",
        "no_trade":root/"data/no_trade_days.csv","recycled":root/"data/recycled_tickers.csv"}
    hashes={k:digest(p) for k,p in paths.items()};assert hashes==EXPECTED
    with duckdb.connect(":memory:") as c:
        c.execute("SET memory_limit='5GB'")
        for k in ("prices","membership"):c.read_parquet(str(paths[k])).create_view(k)
        audit(c)
        for k in ("no_trade","recycled"):
            c.read_csv(str(paths[k]),header=True,all_varchar=True).create_view(k+"_raw")
            cols="ticker,CAST(date AS DATE) AS date" if k=="no_trade" else "ticker"
            c.execute(f"CREATE TEMP TABLE {k} AS SELECT DISTINCT {cols} FROM {k}_raw")
        dates=pd.DatetimeIndex(c.execute("SELECT date FROM prices WHERE ticker='SPY' AND date<=DATE '2025-12-31' ORDER BY date").df().date)
        assert dates.is_unique and dates.is_monotonic_increasing
        d=dates[dates>=pd.Timestamp("2000-01-01")]
        assert len(d)==6539 and hashlib.sha256("\n".join(d.strftime("%Y-%m-%d")).encode()).hexdigest()=="ae3fb07a65a36e29a107ea14cc8a223a0d307dbfd930675b09904d2467612442"
        c.execute("""CREATE TEMP TABLE sessions AS SELECT date,row_number() OVER(ORDER BY date)-1 AS sid
         FROM prices WHERE ticker='SPY' AND date<=DATE '2025-12-31'""")
        names=c.execute("""SELECT DISTINCT ticker FROM membership UNION SELECT 'SPY' ORDER BY ticker""").fetchnumpy()["ticker"].tolist()
        c.register("names_in",pd.DataFrame({"ticker":names,"col_id":np.arange(len(names),dtype=np.int32)}))
        # Load only valid prices; missing matrix entries remain NaN.
        a=c.execute("""SELECT s.sid,n.col_id,p.adj_close AS px FROM prices p JOIN sessions s USING(date)
          JOIN names_in n ON p.ticker=n.ticker LEFT JOIN no_trade nt ON p.ticker=nt.ticker AND p.date=nt.date
          LEFT JOIN recycled r ON p.ticker=r.ticker
          WHERE isfinite(p.adj_close) AND p.adj_close>0 AND coalesce(p.source,'')<>'carried-patch'
          AND nt.ticker IS NULL AND r.ticker IS NULL""").fetchnumpy()
        px=np.full((len(dates),len(names)),np.nan)
        px[a["sid"],a["col_id"]]=a["px"];del a
        spy=px[:,names.index("SPY")];assert np.isfinite(spy).all()
        m=c.execute("""SELECT date,col_id FROM (SELECT max(date) AS date FROM sessions GROUP BY year(date),month(date)) t
          JOIN membership m ON t.date>=m.start AND (m."end" IS NULL OR t.date<m."end")
          JOIN names_in n ON n.ticker=m.ticker WHERE t.date>=DATE '1999-12-01' ORDER BY date,col_id""").df()
    assert hashes=={k:digest(p) for k,p in paths.items()}
    return dates,names,px,spy,m,hashes

def make_panel(dates,names,px,spy,m):
    rows=[];coverage=[]
    signals=dates.to_series().groupby(dates.to_period("M")).max()
    signals=signals.loc["1999-12":"2025-12"]
    assert len(signals)==313
    for t,group in m.groupby("date"):
        t=pd.Timestamp(t);i=dates.get_loc(t);cols=group.col_id.to_numpy(int)
        if i<252:raise AssertionError("insufficient warmup")
        p=px[i-252:i+1,cols];ok=np.isfinite(p).all(axis=0);cols=cols[ok];p=p[:,ok]
        v=scores(p,spy[i-252:i+1])
        if i>=504:
            prior=px[i-504:i-251,cols];ok2=np.isfinite(prior).all(axis=0)
            if ok2.any():
                w=scores(p[:,ok2],spy[i-252:i+1],prior[:,ok2],spy[i-504:i-251])
                v["resid"][ok2]=w["resid"]
        df=pd.DataFrame(v);df["ticker"]=[names[j] for j in cols];df["date"]=t
        # Exclude numerical zero vol from risk-adjusted scores.
        df.loc[df.vol<1e-10,"risk_adj"]=np.nan
        df.loc[~np.isfinite(df.resid)|df.resid.abs().gt(1e6),"resid"]=np.nan
        df=df.sort_values(["raw","ticker"],ascending=[False,True]).reset_index(drop=True)
        df["rank"]=np.arange(1,len(df)+1)
        df["rank_frac"]=(df["rank"]-1)/len(df)
        df["band"]=(df.rank_frac*20).astype(int)
        df["universe"]=len(group);df["eligible"]=len(df)
        for h in (1,3,12):
            nextmonth=t.to_period("M")+h
            if nextmonth not in signals.index or i+1>=len(dates):
                df[f"entry{h}"]=np.nan;df[f"ret{h}"]=np.nan;df[f"valid{h}"]=False;continue
            j=dates.get_loc(signals.loc[nextmonth])+1
            if j>=len(dates):
                df[f"entry{h}"]=np.nan;df[f"ret{h}"]=np.nan;df[f"valid{h}"]=False;continue
            ix=[names.index(k) for k in df.ticker]
            e=px[i+1,ix];end=px[j,ix]
            df[f"entry{h}"]=e
            df[f"ret{h}"]=end/e-1
            df[f"valid{h}"]=True
        coverage.append({"date":str(t.date()),"members":len(group),"eligible252":len(df),"eligible_resid":int(df.resid.notna().sum())})
        rows.append(df)
    return pd.concat(rows,ignore_index=True),coverage

def outcome(v,h,mode):
    r=v[f"ret{h}"]
    if mode=="zero":return r.fillna(0).to_numpy(float)
    if mode=="stress":return np.where(v[f"entry{h}"].notna(),r.fillna(-1),0.).astype(float)
    return r.to_numpy(float)

def eval_panel(p):
    rows=[];selections=[]
    for t,g in p.groupby("date"):
        g=g[g.eligible/g.universe>=.90]
        for factor in FACTORS:
            pool=g[np.isfinite(g[factor])]
            for h in (1,3,12):
                if not len(pool) or not pool[f"valid{h}"].all():continue
                # All monthly observations for h1, calendar quarter/year-end
                # only for nonoverlap h3/h12; annual selection same anchor.
                if h==3 and t.month%3!=0:continue
                if h==12 and t.month!=12:continue
                high=pool[pool.band<4].copy()
                for controls in ("raw","raw_vol"):
                    cells=[]
                    for _,v in high.groupby("band"):
                        if controls=="raw_vol":
                            v=v.copy();v["vband"]=v.vol.gt(v.vol.median()).astype(int)
                            cells.extend(z for _,z in v.groupby("vband"))
                        else:cells.append(v)
                    parts=[]
                    for v in cells:
                        v=v.sort_values([factor,"ticker"],ascending=[False,True])
                        n=len(v)//3
                        if n<3:continue
                        a=v.iloc[:n];b=v.iloc[-n:]
                        parts.append((a,b,n))
                    if not parts:continue
                    for mode in ("zero","stress","observed"):
                        ds=[];missing=[]
                        for a,b,n in parts:
                            ar=outcome(a,h,mode);br=outcome(b,h,mode)
                            if mode=="observed":
                                if np.isfinite(ar).sum()<3 or np.isfinite(br).sum()<3:continue
                                delta=np.nanmean(ar)-np.nanmean(br)
                            else:delta=ar.mean()-br.mean()
                            ds.append((float(delta),n))
                            missing.append((int(a[f"ret{h}"].isna().sum()+b[f"ret{h}"].isna().sum()),2*n))
                        if ds:rows.append({"date":t,"factor":factor,"h":h,"controls":controls,"mode":mode,
                            "spread":sum(x*n for x,n in ds)/sum(n for x,n in ds),"weight":sum(n for x,n in ds),
                            "missing":sum(x for x,n in missing),"n":sum(n for x,n in missing)})
                if h in (1,12) and len(pool)>=30:
                    # For annual decision relevance: same eligible pool; top30
                    # raw candidates, choose top6 by quality vs pure raw top6.
                    top=pool.sort_values(["raw","ticker"],ascending=[False,True]).head(30)
                    baseline=top.head(6);candidate=top.sort_values([factor,"ticker"],ascending=[False,True]).head(6)
                    for mode in ("zero","stress"):
                        a=outcome(candidate,h,mode).mean();b=outcome(baseline,h,mode).mean();c=outcome(top,h,mode).mean()
                        selections.append({"date":t,"factor":factor,"h":h,"mode":mode,"candidate":float(a),"baseline":float(b),
                            "top30":float(c),"delta":float(a-b),"delta_random":float(a-c),"overlap":len(set(candidate.ticker)&set(baseline.ticker)),
                            "pool":len(pool),"candidate_missing":int(candidate[f"ret{h}"].isna().sum()),"baseline_missing":int(baseline[f"ret{h}"].isna().sum())})
    return pd.DataFrame(rows),pd.DataFrame(selections)

def summarize(d,s):
    def stats(v,key):
        a=v[key].to_numpy(float);n=len(a)
        return {"n":n,"mean":float(a.mean()),"median":float(np.median(a)),"positive":int((a>0).sum()),
          "min":float(a.min()),"max":float(a.max())}
    r=[];period=[];selection=[];loo=[]
    for keys,v in d.groupby(["factor","h","controls","mode"]):
        f,h,c,m=keys
        r.append({"factor":f,"h":int(h),"controls":c,"mode":m,**stats(v,"spread"),
          "missing_rate":float(v.missing.sum()/v.n.sum()),"median_weight":float(v.weight.median())})
        if m=="zero":
            for a,b in ((1999,2009),(2010,2019),(2020,2025)):
                g=v[v.date.dt.year.between(a,b)]
                if len(g):period.append({"factor":f,"h":int(h),"controls":c,"period":f"{a}-{b}",**stats(g,"spread")})
            if c=="raw_vol":
                by=v.groupby(v.date.dt.year).spread.mean()
                vals=[v[v.date.dt.year!=y].spread.mean() for y in by.index]
                loo.append({"factor":f,"h":int(h),"years":len(by),"positive_years":int((by>0).sum()),
                    "loo_min":float(min(vals)),"loo_max":float(max(vals))})
    for keys,v in s.groupby(["factor","h","mode"]):
        f,h,m=keys
        row={"factor":f,"h":int(h),"mode":m,**stats(v,"delta"),
            "candidate_mean":float(v.candidate.mean()),"baseline_mean":float(v.baseline.mean()),
            "top30_mean":float(v.top30.mean()),"vs_top30":float(v.delta_random.mean()),
            "mean_overlap":float(v.overlap.mean()),"candidate_missing":int(v.candidate_missing.sum()),"baseline_missing":int(v.baseline_missing.sum())}
        row["periods"]=[]
        for a,b in ((1999,2009),(2010,2019),(2020,2025)):
            g=v[v.date.dt.year.between(a,b)]
            if len(g):row["periods"].append({"period":f"{a}-{b}",**stats(g,"delta")})
        selection.append(row)
    return {"status":"EXPLORATORY_SEEN_SAMPLE","matched":r,"periods":period,"leave_one_year":loo,"selection":selection,
      "limits":["252-session continuous prices required; excludes incomplete-history members, coverage reported",
      "ID is positive-minus-negative days within positive/high raw momentum; jump is negative share of gross positive log returns from top five days; signed trend R2; log momentum/vol; lagged-beta market-adjusted standardized return, not multi-factor residual momentum",
      "Monthly/quarterly/annual fixed calendar endpoints, T+1 close; annual snapshot returns not continuous investable NAV; no transaction fees, risk overlay, or industry constraints",
      "Rank bands and volatility split coarse; no independent sector controls; multiple comparisons, seen sample",
      "Missing outcomes zero and -100% when entry exists are scenarios, not delisting proceeds; unavailable entry treated as no trade/zero"]}

def main():
    p=argparse.ArgumentParser();p.add_argument("--root");p.add_argument("--out");p.add_argument("--selftest",action="store_true");a=p.parse_args()
    if a.selftest:selftest();return
    dates,names,px,spy,m,h=load(a.root)
    panel,cov=make_panel(dates,names,px,spy,m);d,s=eval_panel(panel);r=summarize(d,s)
    r["input_hashes"]=h;r["coverage"]={"months":len(cov),"first":cov[0]["date"],"last":cov[-1]["date"],
       "rank_coverage_min":min(v["eligible252"]/v["members"] for v in cov),"rank_coverage_median":float(np.median([v["eligible252"]/v["members"] for v in cov])),
       "resid_coverage_median":float(np.median([v["eligible_resid"]/v["members"] for v in cov])),"panel_rows":len(panel),
       "rank_gate_months":sum(v["eligible252"]/v["members"]>=.90 for v in cov)}
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    panel.to_csv(out/"sl04a_panel.csv.gz",index=False,compression="gzip")
    d.to_csv(out/"sl04a_matched.csv",index=False);s.to_csv(out/"sl04a_selection.csv",index=False);pd.DataFrame(cov).to_csv(out/"sl04a_coverage.csv",index=False)
    (out/"sl04a.json").write_text(json.dumps(r,indent=2,allow_nan=False))
    # Compact permanent evidence transfer, full summary remains in artifact.
    print("SL04A_RESULT "+json.dumps(r,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
