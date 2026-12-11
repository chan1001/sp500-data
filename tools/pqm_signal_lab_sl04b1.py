"""SL04B1 preregistered post-A2 diagnostic: incremental residual momentum.
Use exact A panel and pinned mirror. Lagged beta from disjoint 252-day window,
recompute A residual and assert parity. Primary annual endpoints, 12 start-month
cohorts. Within top raw quintile match raw rank (5% bands), volatility and
lagged beta (sequential median splits); compare factor best/worst thirds.
Selection comparisons on common residual-eligible pool, six equal slots:
raw6, pure residual6 global, residual6 within raw30, equal rank blend within
raw30, at most one swap (worst residual raw6 if below top30 median; replace
with first raw-ranked outsider above median), low-beta6 and low-vol6 within
raw30. One-swap placebo: same removal, uniform eligible raw30 outsider.
Missing endpoint 0 / -100% if entry exists. Annual full roundtrip cost
stress, not daily NAV, no risk overlay, no claim of live strategy superiority.
"""
import argparse,hashlib,json
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load,scores,outcome
PANEL_SHA="2a44ee2d731271905bdcec46bbcf3e301c1074a278354c51fe47f30cea73abbb"

def augment(panel,dates,names,px,spy):
    idx={k:i for i,k in enumerate(names)};parts=[];maxerr=0.
    for t,g in panel.groupby("date",sort=True):
        g=g.copy();i=dates.get_loc(t);cols=np.array([idx[k] for k in g.ticker])
        g["beta"]=np.nan;g["resid_raw"]=np.nan
        if i>=504:
            p=px[i-252:i+1,cols];pr=px[i-504:i-251,cols]
            ok=np.isfinite(pr).all(axis=0)&np.isfinite(p).all(axis=0)
            if ok.any():
                m=np.diff(np.log(spy[i-504:i-251]));m-=m.mean()
                beta=(m@np.diff(np.log(pr[:,ok]),axis=0))/(m@m)
                e=np.diff(np.log(p[:,ok]),axis=0)-np.diff(np.log(spy[i-252:i+1]))[:,None]*beta
                g.loc[ok,"beta"]=beta;g.loc[ok,"resid_raw"]=e.sum(axis=0)
                z=scores(p[:,ok],spy[i-252:i+1],pr[:,ok],spy[i-504:i-251])["resid"]
                old=g.loc[ok,"resid"].to_numpy()
                assert np.array_equal(np.isfinite(z),np.isfinite(old))
                valid=np.isfinite(z)
                if valid.any():maxerr=max(maxerr,float(np.max(np.abs(z[valid]-old[valid]))))
                np.testing.assert_allclose(z,old,atol=1e-10,rtol=1e-10,equal_nan=True)
        parts.append(g)
    return pd.concat(parts,ignore_index=True),maxerr

def selections(g):
    g=g.sort_values(["raw","ticker"],ascending=[False,True])
    top=g.head(30).copy();raw=top.head(6)
    top["blend"]=top.raw.rank(pct=True,method="average")+top.resid.rank(pct=True,method="average")
    def best(k,v=top,ascending=False):return v.sort_values([k,"ticker"],ascending=[ascending,True]).head(6)
    worst=raw.sort_values(["resid","ticker"],ascending=[True,True]).iloc[0]
    mid=top.resid.median();outs=top.iloc[6:];chosen=raw;eligible=outs.iloc[:0]
    if worst.resid<mid:
        eligible=outs[outs.resid>=mid]
        if len(eligible):
            chosen=pd.concat([raw[raw.ticker!=worst.ticker],eligible.head(1)])
    assert len(chosen)==6
    return {"raw6":raw,"resid_global":best("resid",g),"resid_top30":best("resid"),"blend":best("blend"),
      "one_swap":chosen,"low_beta":best("beta",ascending=True),"low_vol":best("vol",ascending=True)},top,worst,eligible

def selftest():
    g=pd.DataFrame({"ticker":[f"S{i:02d}" for i in range(40)],"raw":np.arange(40,0,-1),
      "resid":np.arange(40),"beta":np.arange(40),"vol":np.arange(40)})
    s,t,w,e=selections(g)
    assert set(s["raw6"].ticker)==set(g.head(6).ticker)
    assert len(set(s["one_swap"].ticker)&set(s["raw6"].ticker))==5
    assert len(e)>0 and s["one_swap"].ticker.iloc[-1]==e.ticker.iloc[0]
    assert all(len(v)==6 and v.ticker.is_unique for v in s.values())
    print("PASS one-swap and ranking synthetic checks")

def calc(panel):
    matched=[];sel=[];rng=np.random.default_rng(20261211);null=[]
    for t,g0 in panel.groupby("date"):
        g=g0[np.isfinite(g0.resid)&np.isfinite(g0.beta)&np.isfinite(g0.vol)].copy()
        if len(g)<30 or len(g)/g0.universe.iloc[0]<.90 or not g.valid12.all():continue
        high=g[g.band<4]
        for control in ("raw_vol","raw_vol_beta"):
            cells=[]
            for _,v in high.groupby("band"):
                for _,z in v.groupby(v.vol.gt(v.vol.median())):
                    if control=="raw_vol_beta":
                        cells.extend(a for _,a in z.groupby(z.beta.gt(z.beta.median())))
                    else:cells.append(z)
            for factor in ("resid","resid_raw","beta","vol"):
                for mode in ("zero","stress"):
                    ds=[];betas=[];vols=[]
                    for v in cells:
                        v=v.sort_values([factor,"ticker"],ascending=[factor in ("beta","vol"),True]);n=len(v)//3
                        if n<2:continue
                        a,b=v.iloc[:n],v.iloc[-n:]
                        ds.append((float(outcome(a,12,mode).mean()-outcome(b,12,mode).mean()),n))
                        betas.append((float(a.beta.mean()-b.beta.mean()),n))
                        vols.append((float(a.vol.mean()-b.vol.mean()),n))
                    if ds:
                        w=sum(n for _,n in ds)
                        matched.append({"date":t,"factor":factor,"control":control,"mode":mode,"spread":sum(d*n for d,n in ds)/w,
                          "weight":w,"beta_gap":sum(d*n for d,n in betas)/w,"vol_gap":sum(d*n for d,n in vols)/w})
        models,top,worst,eligible=selections(g)
        for mode in ("zero","stress"):
            base=outcome(models["raw6"],12,mode).mean()
            swap=len(eligible)>0
            # Matched single-swap placebo keeps same removed stock but chooses
            # uniformly from all 24 outsiders; tests residual filter itself.
            outsider=top.iloc[6:]
            placebo=base
            if swap:
                drop=outcome(pd.DataFrame([worst]),12,mode)[0]
                placebo=base+(outcome(outsider,12,mode).mean()-drop)/6
            for name,v in models.items():
                ret=float(outcome(v,12,mode).mean())
                sel.append({"date":t,"model":name,"mode":mode,"return":ret,"delta":ret-base,
                    "mean_raw":float(v.raw.mean()),"mean_beta":float(v.beta.mean()),"mean_vol":float(v.vol.mean()),
                    "overlap":len(set(v.ticker)&set(models["raw6"].ticker)),"missing":int(v.ret12.isna().sum()),
                    "entry_missing":int(v.entry12.isna().sum()),"swap":swap if name=="one_swap" else False,
                    "swap_vs_random":ret-placebo if name=="one_swap" else 0.})
            if t.month==12:
                draw= np.zeros(4000)
                if swap:draw=(outcome(outsider,12,mode)[rng.integers(0,len(outsider),4000)]-drop)/6+base-placebo
                null.append((mode,float(outcome(models["one_swap"],12,mode).mean()-placebo),draw))
    return pd.DataFrame(matched),pd.DataFrame(sel),null

def stat(v,k):
    a=v[k].to_numpy(float)
    return {"n":len(a),"mean":float(a.mean()),"median":float(np.median(a)),"positive":int((a>0).sum())} if len(a) else {"n":0,"mean":None,"median":None,"positive":0}

def cohort(v,k):
    full=[float(g[k].mean()) for _,g in v.groupby(v.date.dt.month)]
    recent=[float(g[k].mean()) for _,g in v[v.date.dt.year>=2020].groupby(v[v.date.dt.year>=2020].date.dt.month)]
    return {"median":float(np.median(full)),"positive":sum(a>0 for a in full),"min":min(full),"max":max(full),
        "recent_median":float(np.median(recent)),"recent_positive":sum(a>0 for a in recent)}
def summarize(m,s,null):
    ms=[];ss=[];placebo=[]
    for (f,c,mode),v in m.groupby(["factor","control","mode"]):
        dec=v[v.date.dt.month==12]
        ms.append({"factor":f,"control":c,"mode":mode,"dec":stat(dec,"spread"),"cohort":cohort(v,"spread"),
          "dec_weight":float(dec.weight.median()),"dec_beta_gap":float(dec.beta_gap.mean()),"dec_vol_gap":float(dec.vol_gap.mean())})
    for (model,mode),v in s.groupby(["model","mode"]):
        dec=v[v.date.dt.month==12].sort_values("date")
        years=dec.date.dt.year.to_numpy()
        assert np.all(np.diff(years)==1)
        annual={}
        # Full roundtrip flat proportional fee each annual cycle, both sides,
        # even overlapping holdings; endpoint compound only, not daily MDD.
        for bp in (0,10,30):
            a=(1+dec["return"].to_numpy())*(1-bp/10000)**2
            annual[str(bp)]=float(np.prod(a)**(1/len(a))-1)
        row={"model":model,"mode":mode,"dec":stat(dec,"delta"),"dec_return":stat(dec,"return"),
            "cohort":cohort(v,"delta"),"annual_endpoint_cagr":annual,"dec_beta":float(dec.mean_beta.mean()),
            "dec_vol":float(dec.mean_vol.mean()),"dec_raw":float(dec.mean_raw.mean()),"dec_overlap":float(dec.overlap.mean()),
            "dec_missing":int(dec.missing.sum()),"dec_entry_missing":int(dec.entry_missing.sum()),
            "dec_worst_year":float(dec["return"].min()),"dec_std":float(dec["return"].std(ddof=1)),
            "periods":[{"period":f"{a}-{b}",**stat(dec[dec.date.dt.year.between(a,b)],"delta")} for a,b in ((1999,2009),(2010,2019),(2020,2025))]}
        if model=="one_swap":row.update({"dec_swap_years":int(dec.swap.sum()),"dec_vs_random":stat(dec,"swap_vs_random"),"random_cohort":cohort(v,"swap_vs_random")})
        ss.append(row)
    for mode in ("zero","stress"):
        v=[x for x in null if x[0]==mode];obs=float(np.mean([x[1] for x in v]))
        draws=np.stack([x[2] for x in v]).mean(axis=0)
        placebo.append({"mode":mode,"obs":obs,"p05":float(np.quantile(draws,.05)),"p95":float(np.quantile(draws,.95)),
            "upper_tail":float(((draws>=obs).sum()+1)/(len(draws)+1))})
    return {"status":"EXPLORATORY_SEEN_SAMPLE","matched":ms,"selection":ss,"one_swap_placebo":placebo,
        "limits":["Annual endpoints only; fee stress assumes complete annual liquidation/rebuy, not actual costs or daily NAV",
          "Common residual-eligible universe; raw6 proxy not original frozen annual A3+B3, no PIT sector constraint",
          "Sequential median controls do not exactly neutralize beta/vol; gaps reported; correlated cohorts",
          "Residual estimated from market only, no risk-free or multifactor adjustment; post-A2 hypotheses, no independent OOS",
          "Missing entry/outcome scenarios do not certify actual delisting settlement"]}

def main():
    p=argparse.ArgumentParser();p.add_argument("--root");p.add_argument("--panel");p.add_argument("--out");p.add_argument("--selftest",action="store_true");a=p.parse_args()
    if a.selftest:selftest();return
    assert hashlib.file_digest(open(a.panel,"rb"),"sha256").hexdigest()==PANEL_SHA
    panel=pd.read_csv(a.panel,parse_dates=["date"],float_precision="round_trip")
    assert len(panel)==156157 and panel.date.nunique()==313 and not panel.duplicated(["date","ticker"]).any()
    dates,names,px,spy,_,h=load(a.root)
    panel,err=augment(panel,dates,names,px,spy)
    m,s,null=calc(panel);r=summarize(m,s,null)
    r["max_residual_recompute_error"]=err;r["panel_sha256"]=PANEL_SHA;r["input_hashes"]=h
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    m.to_csv(out/"sl04b1_matched.csv",index=False);s.to_csv(out/"sl04b1_selection.csv",index=False)
    panel[["date","ticker","beta","resid_raw","resid"]].to_csv(out/"sl04b1_beta.csv.gz",index=False,compression="gzip")
    (out/"sl04b1.json").write_text(json.dumps(r,indent=2,allow_nan=False))
    print("SL04B1_RESULT "+json.dumps(r,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
