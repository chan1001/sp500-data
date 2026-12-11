"""SL02B2 post-B1 exploration: test simple low B50 in frozen normal R3a.
Primary: same execution & T-close R3a; B50 upper<.40 vs lower>.60.
Outcome: frozen LOCK NAV from T+1 close to T+21, plus excess SPY and worst
cumulative loss vs T+1 start. Fixed 20 grid phases; no threshold tuning.
Coarse control: SPY trailing 20d bands +/-3%; stronger: additionally distance
to MA200 (0,3%, and 10% cutoffs incl negatives) and current LOCK target exposure
(<=.5 vs >.5). Use >=2 per arm per cell; weights=min arm counts.
Phases and overlapping periods descriptive only. No strategy changes.
"""
import argparse,json,hashlib,base64,gzip
from pathlib import Path
import pandas as pd
import numpy as np
from pqm_signal_lab_sl02b import load_bridge,analyze,metric

def calc(x):
    x=x.copy()
    nav=x.lock_nav.to_numpy(float)
    # Outcome measured after execution close. Excludes execution day fee/return.
    loss=np.full(len(x),np.nan)
    for i in range(len(x)-21):loss[i]=min(0.,float((nav[i+2:i+22]/nav[i+1]-1).min()))
    x["worst20"]=loss
    x["weak"]=x.b50.notna()&x.upper50.lt(.4)
    x["strong"]=x.b50.notna()&x.lower50.gt(.6)
    x["normal"]=x.signal.eq(1)&x.execution.eq(1)&x.valid_next
    x["banddist"]=pd.cut(x.spy_ratio,[-np.inf,0,.03,.10,np.inf],labels=False)
    x["bandexposure"]=pd.cut(x.lock_target_exposure,[-np.inf,.5,np.inf],labels=False)
    x["year"]=x.index.year
    # Grid anchored to actual research dates, not inception.
    x=x.loc["2000-01-01":"2025-12-31"]
    def diff(v,k,keys):
        v=v[v.normal&(v.weak|v.strong)].dropna(subset=[k])
        if not keys: groups=[v]
        else: groups=[g for _,g in v.groupby(keys,dropna=True)]
        cells=[];nweak=nstrong=0
        for g in groups:
            a=g.loc[g.weak,k];b=g.loc[g.strong,k]
            nweak+=len(a);nstrong+=len(b)
            if min(len(a),len(b))>=2: cells.append((float(a.mean()-b.mean()),min(len(a),len(b))))
        n=sum(w for _,w in cells)
        return {"diff":sum(d*w for d,w in cells)/n if n else None,"weight":n,
                "cells":len(cells),"weak_n":nweak,"strong_n":nstrong}
    outcomes=("spy_fwd20","lock_nav_fwd20","lock_excess20","worst20")
    methods={"raw":[],"coarse":["band20"],"stronger":["band20","banddist","bandexposure"]}
    def summarize(vs):
        rows=[]
        for k in outcomes:
            for name,keys in methods.items():
                a=[diff(v,k,keys) for v in vs];z=[d["diff"] for d in a if d["diff"] is not None]
                rows.append({"outcome":k,"method":name,"valid_phases":len(z),
                    "positive":sum(d>0 for d in z),"median":float(np.median(z)) if z else None,
                    "min":min(z) if z else None,"max":max(z) if z else None,
                    "median_weight":float(np.median([d["weight"] for d in a])),
                    "weak_n_range":[min(d["weak_n"] for d in a),max(d["weak_n"] for d in a)],
                    "strong_n_range":[min(d["strong_n"] for d in a),max(d["strong_n"] for d in a)]})
        return rows
    grids=[x.iloc[i::20] for i in range(20)]
    phase_summary=summarize(grids)
    periods=[]
    for a,b in (("2000","2009"),("2010","2019"),("2020","2025")):
        v=x.loc[a:b]
        for k in outcomes:
            for name,keys in methods.items():
                periods.append({"period":a+"-"+b,"outcome":k,"method":name,**diff(v,k,keys)})
    # Leave-one-calendar-year sensitivity on the 20 grid phases. Not OOS.
    loo=[]
    for y in sorted(x.year.unique()):
        vals=[diff(v[v.year!=y],"lock_excess20",methods["stronger"]) for v in grids]
        ds=[z["diff"] for z in vals if z["diff"] is not None]
        loo.append({"excluded_year":int(y),"valid_phases":len(ds),"median":float(np.median(ds)) if ds else None})
    # Nonoverlap event timeline, no parameter search. Same chronological selection
    # across weak/strong would overrepresent strong; report weak events only.
    events=[];prior=-20
    for i,(t,v) in enumerate(x.iterrows()):
        if v.normal and v.weak and i-prior>=20 and pd.notna(v.lock_excess20):
            prior=i
            events.append({"date":str(t.date()),"year":int(t.year),"b50":float(v.b50),
               "spy":float(v.spy_fwd20),"lock":float(v.lock_nav_fwd20),"excess":float(v.lock_excess20),
               "target_exposure":float(v.lock_target_exposure),"worst":float(v.worst20)})
    ev=pd.DataFrame(events)
    peryear=ev.groupby("year").agg(n=("excess","size"),mean_excess=("excess","mean"),sum_excess=("excess","sum")).reset_index()
    # Descriptive event sums are not portfolio returns.
    extremes=peryear.sort_values("sum_excess").iloc[np.r_[0:min(3,len(peryear)),max(0,len(peryear)-3):len(peryear)]].drop_duplicates()
    return {"status":"EXPLORATORY_SEEN_SAMPLE","phase_summary":phase_summary,"periods_overlapping":periods,"loo_excess_stronger":loo,
            "declustered_weak":{"n":len(ev),"spy":metric(ev.spy),"lock":metric(ev.lock),"excess":metric(ev.excess),
               "worst":metric(ev.worst),"target_exposure":metric(ev.target_exposure),"year_count":int(ev.year.nunique()),"extreme_years":extremes.to_dict("records"),
               "events":events},
            "limits":["Post B1 hypothesis, all history seen","No independent phase inference","Matching coarse, especially sparse tails",
               "Target exposure not actual holdings; no causal return or new strategy performance claim","Worst20 is lowest cumulative return vs T+1 close, not peak-to-trough MDD"]}

def main():
    p=argparse.ArgumentParser();p.add_argument("--breadth",required=True);p.add_argument("--bridge",required=True);p.add_argument("--evidence",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    e=json.loads(Path(a.evidence).read_text()); f,meta=load_bridge(a.bridge)
    raw=Path(a.breadth).read_bytes();assert hashlib.sha256(raw).hexdigest()==e["summary"]["provenance"]["breadth_csv_sha256"]
    assert meta["summary"]["raw_sha256"]==e["summary"]["provenance"]["bridge_raw_sha256"]
    b=pd.read_csv(a.breadth,parse_dates=["date"]).set_index("date")
    x,_,_=analyze(f,b)
    r=calc(x);r["provenance"]={"b1_run":e["run_id"],"breadth_sha256":hashlib.sha256(raw).hexdigest(),"bridge_sha256":meta["summary"]["raw_sha256"]}
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    (out/"sl02b2.json").write_text(json.dumps(r,indent=2,allow_nan=False))
    raw=(out/"sl02b2.json").read_bytes();enc=base64.b64encode(gzip.compress(raw,mtime=0)).decode()
    brief={**r,"declustered_weak":{k:v for k,v in r["declustered_weak"].items() if k!="events"}}
    print("SL02B2_RESULT "+json.dumps(brief,separators=(",",":"),allow_nan=False))
    print("SL02B2_META "+json.dumps({"raw_sha256":hashlib.sha256(raw).hexdigest(),"chars":len(enc)}))
    for i in range(0,len(enc),3000):print("SL02B2_DATA "+str(i//3000)+" "+enc[i:i+3000])

if __name__=="__main__":main()
