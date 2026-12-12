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
        j=dates.get_loc(t);ids=g.col_id.to_numpy(int);p=px[j-252:j+1,ids];ok=np.isfinite(p).all(axis=0);ids=ids[ok];p=p[:,ok];top=ids[np.lexsort((ids,-(p[-1]/p[0]-1)))[:30]]
        active=q[(q.date_added_dt<=t)&(q.date_removed_dt.isna()|(q.date_removed_dt>t))&q.cik0.notna()]
        counts={k:0 for k in ("lawcal","dated","agree","conflict","new_dated","event_match","unresolved")}
        for i in top:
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
            details.append(dict(date=str(t.date()),ticker=label,lawcal=lc,dated=dc,figi=next(iter(ds)) if dc else None,event=event,conflict=conflict,observed=sorted(set(near.as_of)) if dc else []))
        rows.append(dict(date=str(t.date()),**counts))
    # Fiscal coverage for two predeclared complete candidate years. Not return test.
    pilot=[x for x in details if x["date"][:4] in ("2020","2024") and not x["conflict"] and x["lawcal"]]
    snapshots=[];access=[]
    for c in sorted({x["lawcal"] for x in pilot}):
        url=f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c}.json"
        try:
            raw=get(url);doc=json.loads(raw);assert int(doc["cik"])==int(c)
            access.append(dict(cik=c,status="OK",sha256=hashlib.sha256(raw).hexdigest()))
            for x in pilot:
                if x["lawcal"]==c:
                    z=extract(doc,date.fromisoformat(x["date"]))
                    snapshots.append(dict(**x,data=z))
        except Exception as ex:access.append(dict(cik=c,status="BLOCKED",error=str(ex)))
        time.sleep(.5)
    coverage={}
    for y in ("2020","2024"):
        z=[x for x in snapshots if x["date"].startswith(y)]
        coverage[y]=dict(n=len(z),admitted=sum(x["data"] is not None for x in z),factors={k:sum(x["data"] is not None and x["data"]["factors"][k] is not None for x in z) for k in ("roa","roe","gross_assets","ocf_assets","fcf_assets","accrual_quality","revenue_growth","asset_growth")})
    result=dict(status="CANDIDATE_ONLY",sources=SOURCES,hashes=hashes,source_rows={k:len(v) for k,v in data.items()},annual=rows,conflicts=[x for x in details if x["conflict"]],new_candidates=[x for x in details if not x["lawcal"] and (x["dated"] or x["event"]) and not x["conflict"]],pilot_coverage=coverage,pilot_access=access,limits=["Dated observations within 92 calendar days either side of anchor are retrospective identity evidence, not formation features. Delisting date suffix tolerance 62 days. Third-party reconstruction and SEC-derived data may share sources; no independent primary filing validation yet. Pilot uses candidate CIKs, not admitted universe. No return estimates."])
    (out/"slx12.json").write_text(json.dumps(result,indent=2,default=str));(out/"identity_details.json").write_text(json.dumps(details,indent=2));(out/"pilot_facts.json").write_text(json.dumps(snapshots,indent=2,default=str))
    print("SLX12_RESULT "+json.dumps(result,separators=(",",":"),default=str),flush=True)
if __name__=="__main__":main()
