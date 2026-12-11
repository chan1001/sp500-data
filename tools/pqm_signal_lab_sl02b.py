"""SL-02B1 (post-A exploratory protocol, defined before B outcomes).
Exact date join of immutable fixture state and PIT mirror breadth. No trade rules.
Signal T; outcomes from next execution close to 5/20/60 sessions later.
Primary recovery observation: robust B50<40% at least once in prior 20 sessions,
today robust B50>=40% and AD-net>40%. Compare with same weak-history universe.
Controls fixed before run: same frozen market state, 20d SPY return bands (-3%,+3%),
1d return bands (-1%,+1%), distance to MA200 (-3%,0,+3%).
No search; 20 fixed nonoverlap grids; matched cells >=2 per arm; post-A seen sample.
"""
import base64,gzip,hashlib,json,argparse
from pathlib import Path
import numpy as np
import pandas as pd

STATE={0:"off",1:"r3a",2:"top6"}
H=(5,20,60)
def sha(b): return hashlib.sha256(b).hexdigest()
def load_bridge(path):
    x=json.loads(Path(path).read_text())
    enc=x["base64"]
    assert len(enc)==x["summary"]["base64_chars"]
    packed=base64.b64decode(enc,validate=True)
    assert sha(packed)==x["summary"]["gzip_sha256"]
    raw=gzip.decompress(packed)
    assert sha(raw)==x["summary"]["raw_sha256"]
    z=json.loads(raw)
    assert z["fixture_sha256"]==x["summary"]["fixture_sha256"]
    assert z["source_commit"]==x["export_commit"]
    f=pd.DataFrame({k:v for k,v in z.items() if isinstance(v,list) and k!="date"},index=pd.to_datetime(z["date"]))
    assert f.index.is_unique and f.index.is_monotonic_increasing
    assert np.array_equal(f.signal.values[:-1],f.execution.values[1:])
    assert len(f)==x["summary"]["rows"]
    return f,x

def metric(s):
    s=s.dropna()
    return {"n":len(s),"mean":float(s.mean()) if len(s) else None,
            "median":float(s.median()) if len(s) else None,"loss":float((s<0).mean()) if len(s) else None}

def analyze(f,b):
    b=b.sort_index()
    assert b.index.is_unique
    # Keep frozen time index intact before shifting; exact next date comparison.
    x=f.join(b.rename(columns={"spy":"mirror_spy"}),how="left")
    both=f.index.intersection(b.index); missing=f.index.difference(b.index)
    only=b.index.difference(f.index)
    assert len(both)==6539 and len(only)==0, (len(both),len(only))
    assert len(f)==6540
    ds=f.index.to_series()
    mirror_next=b.index.to_series().shift(-1)
    x["valid_next"]=ds.shift(-1).eq(mirror_next.reindex(f.index))
    # Missing dates explicitly remain in fixture. State and outcomes use original fixture sequence.
    x["state"]=x.signal.map(STATE)
    x["prior_state"]=x.execution.map(STATE)
    x["spy_ratio"]=x.spy/x.spy_ma200-1
    x["spy_ret1_frozen"]=x.spy.pct_change(fill_method=None)
    x["spy_ret20_frozen"]=x.spy.pct_change(20,fill_method=None)
    for h in H:
        for k in ("spy","lock_nav","b0_nav"):
            x[f"{k}_fwd{h}"]=x[k].shift(-1-h)/x[k].shift(-1)-1
        x[f"lock_excess{h}"]=x[f"lock_nav_fwd{h}"]-x[f"spy_fwd{h}"]
    r=x.spy.pct_change(fill_method=None)-x.mirror_spy.pct_change(fill_method=None)
    mr=x.mirror_spy/x.spy
    align={"fixture_n":len(f),"mirror_n":len(b),"matched":len(both),
      "fixture_only":[str(d.date()) for d in missing],"mirror_only":[str(d.date()) for d in only],
      "missing_first_or_last":all(d in (f.index[0],f.index[-1]) for d in missing),
      "valid_next_count":int(x.valid_next.sum()),
      "spy_daily_return_absdiff":{str(q):float(r.abs().quantile(q)) for q in (.5,.95,.99,1.)},
      "mirror_to_frozen_spy_ratio_minmax":[float(mr.min()),float(mr.max())],
      "spy_ma200_sign_disagreements":int((((x.spy_ratio>0)!=x.spy_on)&x.spy_on.notna()).sum())}
    assert len(both)>0
    # Event dates reflect T-close decisions, current execution represents T-1 decision.
    events=[]
    for t,v in x.loc[x.signal!=x.execution].iterrows():
        a,c=int(v.execution),int(v.signal)
        if a==0: kind="recover_top6" if c==2 else "recover_r3a"
        elif c==0: kind="exit"
        elif a==2 and c==1: kind="switch_r3a"
        else: kind="unexpected"
        row={"date":str(t.date()),"type":kind,"before":STATE[a],"after":STATE[c],"aligned":bool(v.valid_next),
          "exec_date":str(ds.shift(-1).loc[t].date()) if pd.notna(ds.shift(-1).loc[t]) else None}
        for k in ("b50","b150","b200","ad_net","spy_ratio","spy_ret20_frozen","lock_target_exposure"):
            row[k]=float(v[k]) if pd.notna(v[k]) else None
        for h in H:
            for k in ("spy","lock_nav","b0_nav"):
                field=f"{k}_fwd{h}";row[field]=float(v[field]) if pd.notna(v[field]) else None
        events.append(row)
    ev=pd.DataFrame(events)
    trans=[]
    for kind,g in ev.groupby("type"):
        valid=g[g.aligned]
        trans.append({"type":kind,"all_events":len(g),"aligned":len(valid),
          "breadth_median":{k:float(valid[k].median()) if valid[k].count() else None for k in ("b50","b150","b200","ad_net")},
          "forward":{f"{k}{h}":metric(valid[f"{k}_fwd{h}"]) for h in H for k in ("spy","lock_nav","b0_nav")}})
    x["prior_weak"]=(x.upper50.lt(.4)&x.b50.notna()).shift(1).rolling(20,min_periods=20).max().eq(1)
    # Unknown or boundary-spanning values cannot establish either arm.
    known=x.b50.notna()&x.ad_net.notna()
    x["recovery"]=known&x.lower50.ge(.4)&x.ad_lower.gt(.4)
    x["no_recovery"]=known&((x.upper50.lt(.4))|(x.ad_upper.le(.4)))
    x["eligible"]=x.prior_weak&x.valid_next&(x.recovery|x.no_recovery)
    x["band20"]=pd.cut(x.spy_ret20_frozen,[-np.inf,-.03,.03,np.inf],labels=False)
    x["band1"]=pd.cut(x.spy_ret1_frozen,[-np.inf,-.01,.01,np.inf],labels=False)
    x["bandma"]=pd.cut(x.spy_ratio,[-np.inf,-.03,0,.03,np.inf],labels=False)
    keys=["band20","band1","bandma"]
    def contrast(v,k,matched):
        v=v[v.eligible]
        a=v.loc[v.recovery,k].dropna();c=v.loc[v.no_recovery,k].dropna()
        raw=float(a.mean()-c.mean()) if min(len(a),len(c))>=2 else None
        if not matched: return {"a":metric(a),"b":metric(c),"diff":raw}
        cells=[]
        for _,g in v.groupby(keys,dropna=True):
            a=g.loc[g.recovery,k].dropna();c=g.loc[g.no_recovery,k].dropna()
            if min(len(a),len(c))>=2: cells.append((float(a.mean()-c.mean()),min(len(a),len(c))))
        n=sum(w for _,w in cells)
        return {"diff":sum(d*w for d,w in cells)/n if n else None,"matched_weight":n,"cells":len(cells)}
    # Stable grid origin = first actual 2000-2025 mirror date, not fixture inception.
    grid=x.loc[b.index]
    phases=[]
    for phase in range(20):
        sub=grid.iloc[phase::20]
        for state in STATE.values():
            v=sub[sub.state.eq(state)]
            for k in ("spy_fwd20","lock_nav_fwd20","lock_excess20"):
                phases.append({"phase":phase,"state":state,"outcome":k,"raw":contrast(v,k,False),"matched":contrast(v,k,True)})
    summaries=[]
    for state in STATE.values():
        for k in ("spy_fwd20","lock_nav_fwd20","lock_excess20"):
            for method in ("raw","matched"):
                group=[p[method] for p in phases if p["state"]==state and p["outcome"]==k]
                a=[p["diff"] for p in group if p["diff"] is not None]
                summaries.append({"state":state,"outcome":k,"method":method,"valid_phases":len(a),"positive":sum(v>0 for v in a),
                  "median":float(np.median(a)) if a else None,"min":min(a) if a else None,"max":max(a) if a else None,
                  "median_matched_weight":float(np.median([p["matched_weight"] for p in group])) if method=="matched" else None})
    periods=[]
    for start,end in (("2000","2009"),("2010","2019"),("2020","2025")):
        for state in STATE.values():
            v=grid.loc[start:end];v=v[v.state.eq(state)]
            periods.append({"period":start+"-"+end,"state":state,"raw":contrast(v,"spy_fwd20",False),"matched":contrast(v,"spy_fwd20",True)})
    # Event independence: one first qualifying recovery per 20 sessions, by chronological greed.
    selected=[];last=-20
    for i,(t,v) in enumerate(grid.iterrows()):
        if i-last>=20 and v.eligible and v.recovery and pd.notna(v.spy_fwd20):
            last=i;selected.append((t,v))
    recovery_events=[{"date":str(t.date()),"state":v.state,"b50":float(v.b50),"ad_net":float(v.ad_net),
      "spy_fwd20":float(v.spy_fwd20),"lock_fwd20":float(v.lock_nav_fwd20)} for t,v in selected]
    # Matched-cell permutation placebo on fixed phase zero, conditional on group counts.
    rng=np.random.default_rng(20261211)
    placebo=[]
    for state in STATE.values():
        v=grid.iloc[::20];v=v[v.state.eq(state)&v.eligible]
        cells=[]
        for _,g in v.dropna(subset=["spy_fwd20"]).groupby(keys,dropna=True):
            a=g.recovery.to_numpy(bool);r=g.spy_fwd20.to_numpy(float)
            if min(a.sum(),(~a).sum())>=2: cells.append((r,int(a.sum()),min(int(a.sum()),int((~a).sum())),float(r[a].mean()-r[~a].mean())))
        n=sum(c[2] for c in cells)
        obs=sum(c[2]*c[3] for c in cells)/n if n else None
        null=[]
        if n:
            for _ in range(1000):
                d=0
                for r,a,w,_ in cells:
                    z=rng.permutation(r);d+=w*(z[:a].mean()-z[a:].mean())
                null.append(d/n)
        placebo.append({"state":state,"weight":n,"observed":obs,"null_p05":float(np.quantile(null,.05)) if null else None,
          "null_p95":float(np.quantile(null,.95)) if null else None,
          "upper_tail_fraction":float((np.sum(np.array(null)>=obs)+1)/1001) if null else None,
          "scope":"conditional shuffle diagnostic, not valid independent p-value under serial dependence"})
    return x,ev,{"status":"EXPLORATORY_SEEN_SAMPLE","alignment":align,"state_days":{str(k):int(v) for k,v in grid.state.value_counts().items()},
      "transitions":trans,"phase_summary":summaries,"phase_detail":phases,"periods_overlapping":periods,
      "declustered_recovery_events":recovery_events,"placebo_phase0":placebo,
      "limits":["Frozen fixture and later PIT mirror are different data sources; no new strategy backtest",
                "T+1 close to T+1+h close, excludes entry day movement; future state changes remain in outcomes",
                "All phase offsets share history; sparse matched cells; no untouched OOS",
                "Recovery rule chosen after A/A2, not independently preregistered on unseen data",
                "B0 fixture not necessarily legacy R3a cost convention; target exposure not actual holdings",
                "Prior weak lookback requires 20 observed sessions; no future data in definition"]}

def main():
    p=argparse.ArgumentParser();p.add_argument("--breadth",required=True);p.add_argument("--bridge",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    f,meta=load_bridge(a.bridge)
    b=pd.read_csv(a.breadth,parse_dates=["date"]).set_index("date")
    assert hashlib.sha256("\n".join(b.index.strftime("%Y-%m-%d")).encode()).hexdigest()=="ae3fb07a65a36e29a107ea14cc8a223a0d307dbfd930675b09904d2467612442"
    x,ev,r=analyze(f,b)
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    x.to_csv(out/"sl02b_daily.csv");ev.to_csv(out/"sl02b_transitions.csv",index=False)
    r["provenance"]={"fixture":meta["summary"]["fixture_sha256"],"bridge_raw_sha256":meta["summary"]["raw_sha256"],
      "breadth_csv_sha256":sha(Path(a.breadth).read_bytes()),"export_commit":meta["export_commit"],"export_run":meta["export_run"]}
    (out/"sl02b.json").write_text(json.dumps(r,indent=2,allow_nan=False))
    print("SL02B_RESULT "+json.dumps({k:v for k,v in r.items() if k not in ("phase_detail","declustered_recovery_events")},separators=(",",":"),allow_nan=False))
    # Include exact evidence as compressed log chunks for durable archive without cross-repo tokens.
    raw=(out/"sl02b.json").read_bytes();enc=base64.b64encode(gzip.compress(raw,mtime=0)).decode()
    print("SL02B_RESULT_META "+json.dumps({"raw_sha256":sha(raw),"chars":len(enc)}))
    for i in range(0,len(enc),3000):print("SL02B_RESULT_DATA "+str(i//3000)+" "+enc[i:i+3000])

if __name__=="__main__": main()
