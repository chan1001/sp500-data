"""SLX12: actual dated FIGI/CIK overlap and matched source checks; candidate only."""
import argparse,io,json,hashlib,re,urllib.request,time
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_slx10c import URL,BLOB,norm
from pqm_signal_lab_slx09b import get
from pqm_signal_lab_slx10b import extract
from datetime import date
SOURCES={"lawcal":(URL,BLOB),"obs":("https://raw.githubusercontent.com/royelee/delist-detection/main/output/observation_map.csv","cba0cfd92b26e2b7f846712ebe9581443d0e5802"),"sec":("https://raw.githubusercontent.com/royelee/delist-detection/main/output/securities.csv","e1a87748fa00fc7c6361d9e30cdd922d36153d1c"),"events":("https://raw.githubusercontent.com/royelee/delist-detection/main/output/delistings.csv","7a5916b226d0f85cd8283a2899a5ca9e3845e180")}
def read(key):
    url,sha=SOURCES[key]
    with urllib.request.urlopen(url,timeout=30) as r:b=r.read()
    assert hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==sha,key
    return pd.read_csv(io.BytesIO(b),dtype=str).fillna(""),hashlib.sha256(b).hexdigest()
def cik(x):return str(x).zfill(10) if re.fullmatch(r"[0-9]{1,10}",str(x)) and int(x)>0 else None
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--root",required=True);ap.add_argument("--out",required=True);a=ap.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    data={};hashes={}
    for k in SOURCES:data[k],hashes[k]=read(k)
    q,o,s,e=[data[k] for k in ("lawcal","obs","sec","events")]
    q["norm"]=q.symbol.map(norm);q["cik0"]=q.cik.map(cik)
    for k in ("date_added","date_removed","created_at"):q[k+"_dt"]=pd.to_datetime(q[k].str.rstrip("*"),errors="coerce")
    o["norm"]=o.ticker.map(norm);o["when"]=pd.to_datetime(o.as_of,errors="coerce");o["cik0"]=o.issuer_cik.map(cik)
    s["cik0"]=s.issuer_cik.map(cik);e["norm"]=e.ticker.map(norm);e["when"]=pd.to_datetime(e.delist_date,errors="coerce");e["cik0"]=e.cik.map(cik)
    # Security master issuer must agree with observation issuer. No synthetic IDs silently promoted.
    secmap=s.groupby("sec_id").cik0.agg(lambda x:set(x.dropna())).to_dict()
    o=o[o.status.eq("mapped")&o.cik0.notna()&o.sec_id.ne("")&o.in_ticker_history.str.lower().eq("true")]
    o=o[o.apply(lambda r:secmap.get(r.sec_id)=={r.cik0},axis=1)]
    dates,names,px,spy,m,ph=load(a.root);rows=[];details=[]
    for t,g in m.groupby("date"):
        t=pd.Timestamp(t)
        if not(2009<=t.year<=2025 and t.month==12):continue
        j=dates.get_loc(t);ids=g.col_id.to_numpy(int);p=px[j-252:j+1,ids];ok=np.isfinite(p).all(axis=0);ids=ids[ok];p=p[:,ok];top=ids[np.lexsort((ids,-(p[-1]/p[0]-1)))]
        active=q[(q.date_added_dt<=t)&(q.date_removed_dt.isna()|(q.date_removed_dt>t))&q.cik0.notna()]
        counts={k:0 for k in ("lawcal","dated","agree","conflict","new_dated","event_match","unresolved")}
        for position,i in enumerate(top,1):
            label=names[i];match=re.fullmatch(r"(.+)-(\d{6})(?:_crsp)?",label);base=match[1] if match else label
            v=active[active.norm==norm(label)]
            if v.cik0.nunique()!=1 and match:
                end=pd.to_datetime(match[2]+"01",format="%Y%m%d");v=active[(active.norm==norm(base))&active.date_removed_dt.notna()&((active.date_removed_dt-end).dt.days.abs()<=62)&(active.created_at_dt<=t)]
            lc=set(v.cik0.dropna());lc=next(iter(lc)) if len(lc)==1 else None
            near=o[(o.norm==norm(base))&((o.when-t).dt.days.abs()<=92)]
            dc=set(near.cik0.dropna());ds=set(near.sec_id)
            dc=next(iter(dc)) if len(dc)==1 and len(ds)==1 else None
            event=None
            if match:
                end=pd.to_datetime(match[2]+"01",format="%Y%m%d");ev=e[(e.norm==norm(base))&((e.when-end).dt.days.abs()<=62)&e.delist_filing_accession.ne("")&e.cik0.notna()]
                ec=set(ev.cik0);event=next(iter(ec)) if len(ec)==1 else None
            counts["lawcal"]+=int(lc is not None);counts["dated"]+=int(dc is not None);counts["agree"]+=int(lc is not None and lc==dc)
            conflict=len({x for x in (lc,dc,event) if x is not None})>1
            counts["conflict"]+=int(conflict);counts["new_dated"]+=int(not lc and dc is not None and not conflict)
            counts["event_match"]+=int(event is not None and not conflict)
            counts["unresolved"]+=int(conflict or not any((lc,dc,event)))
            details.append(dict(date=str(t.date()),rank=position,ticker=label,lawcal=lc,dated=dc,figi=next(iter(ds)) if dc else None,event=event,conflict=conflict,observed=sorted(set(near.as_of)) if dc else []))
        rows.append(dict(date=str(t.date()),**counts))

    # Apply only existing evidence-backed label/era overrides; do not expand across unknown eras.
    old=[r for i in range(4) for r in json.loads(Path(f"evidence/slx13_panel_shard{i}.json").read_text())["result"]["rows"]]
    oldmap={(r["date"],r["ticker"]):r for r in old}
    overrides={("AVGO",2014):"0001441634",("AVGO",2015):"0001441634",("CI",2015):"0000701221",("XOM",2022):"0000034088"}
    for r in details:
        y=int(r["date"][:4]);label=r["ticker"];oldr=oldmap.get((r["date"],label))
        if oldr:
            r["cik"]=oldr["cik"];r["level"]=oldr["level"];continue
        cc=overrides.get((label,y))
        if label=="FTI-201701" and y<=2016:cc="0001135152"
        if label in ("FOX-201903","FOXA-201903") and y<=2018:cc="0001308161"
        if label=="FBIN" and y>=2023:cc="0001519751"
        if label=="GAP" and y>=2024:cc="0000039911"
        if label=="VIAV" and 2019<=y<=2025:cc="0000912093"
        if label=="WYND" and 2019<=y<=2020:cc="0001361658"
        vals=[x for x in (r["lawcal"],r["dated"],r["event"]) if x]
        level="primary" if cc else "unresolved"
        if not cc and not r["conflict"] and vals:
            cc=vals[0];level="two_source" if r["lawcal"] and (r["dated"]==cc or r["event"]==cc) else "single"
        if label=="AABA" and y>=2017:cc=None;level="non_operating"
        r["cik"]=cc;r["level"]=level
    assert len({(r["date"],r["ticker"]) for r in details})==len(details)
    annual=[];oldids={r["cik"] for r in old if r["cik"]}
    for yr in range(2009,2026):
        a=[r for r in details if int(r["date"][:4])==yr]
        assert len(a)>=100
        for lab,b in (("top30",a[:30]),("top100",a[:100]),("all_eligible",a)):
            c={r["cik"] for r in b if r["cik"]}
            annual.append(dict(year=yr,group=lab,n=len(b),candidate=sum(bool(r["cik"]) for r in b),strict=sum(r["level"] in ("primary","two_source") for r in b),conflict=sum(r["conflict"] and not r["cik"] for r in b),existing_cik=sum(r["cik"] in oldids for r in b),unique_ciks=len(c)))
    totals=[]
    for lab,cut in (("top30",30),("top100",100),("all_eligible",10000)):
        b=[r for r in details if r["rank"]<=cut];c={r["cik"] for r in b if r["cik"]}
        totals.append(dict(group=lab,n=len(b),candidate=sum(bool(r["cik"]) for r in b),strict=sum(r["level"] in ("primary","two_source") for r in b),unique_ciks=len(c),new_ciks=len(c-oldids),existing_cik_rows=sum(r["cik"] in oldids for r in b),unresolved_conflicts=sum(r["conflict"] and not r["cik"] for r in b)))
    res=dict(status="IDENTITY_COVERAGE_ONLY",source_hashes=hashes,price_hashes=ph,annual=annual,totals=totals,limits=["Candidate CIK coverage not financial data coverage. Existing historical prices require 253 consecutive valid closes. Top30 prior resolved identities reused. Date-proximate observations and suffix events retrospective, not verified independently for new universe. No new SEC downloads, no independent alpha returns."])
    (out/"result.json").write_text(json.dumps(res,indent=2));(out/"identity_candidates.json").write_text(json.dumps(details,indent=2));print("SLX16B_RESULT "+json.dumps(res,separators=(",",":")),flush=True)
if __name__=="__main__":main()
