"""SLX14B: quarterly and TTM feasibility on the predeclared 2020/2024 pilot.
No returns; exact fiscal boundaries, no filing on/after cutoff.
"""
import argparse,json,math,hashlib,time
from pathlib import Path
from datetime import date,timedelta
from pqm_signal_lab_slx09b import get
from pqm_signal_lab_slx10b import TAGS,extract,pick
def quarterly_rows(doc,tags,cut):
    result={}
    for rank,tag in enumerate(tags):
        for r in doc.get("facts",{}).get("us-gaap",{}).get(tag,{}).get("units",{}).get("USD",[]):
            if r.get("form") not in ("10-Q","10-Q/A") or not r.get("accn"):continue
            try:
                end=date.fromisoformat(r["end"]);start=date.fromisoformat(r["start"]);filed=date.fromisoformat(r["filed"]);v=float(r["val"])
                if not(start<=end<=filed<cut and 70<=(end-start).days<=300 and math.isfinite(v)):continue
            except (KeyError,ValueError,TypeError):continue
            key=(end,start,filed,r["accn"],rank,tag);result.setdefault(key,set()).add(v)
    return [dict(end=k[0],start=k[1],filed=k[2],accn=k[3],rank=k[4],tag=k[5],v=next(iter(v))) for k,v in result.items() if len(v)==1]
def paired(rs,end,start,prev_start):
    cur=pick(rs,end,start)
    if not cur:return None,None
    # Matching fiscal year start plus comparable elapsed duration. No nearest arbitrary quarter.
    options={r["end"] for r in rs if r["start"]==prev_start and 350<=(end-r["end"]).days<=380 and abs((end-start).days-(r["end"]-prev_start).days)<=7}
    if len(options)!=1:return cur,None
    return cur,pick(rs,next(iter(options)),prev_start)
def extract_q(doc,cut):
    z=extract(doc,cut)
    if not z:return None
    annual_end=z["period_end"];start=annual_end+timedelta(days=1);prev_start=z["start"]
    rs={k:quarterly_rows(doc,TAGS[k],cut) for k in ("income","revenue","ocf")}
    ends={r["end"] for r in rs["income"] if r["start"]==start and (cut-r["end"]).days<=180}
    if not ends:return None
    end=max(ends)
    if not 70<=(end-start).days<=300:return None
    out={};fields={}
    for k,rr in rs.items():
        cur,prev=paired(rr,end,start,prev_start);annual=z["fields"][k]
        fields[k]={"current_ytd":cur,"previous_ytd":prev,"annual":annual}
        if cur and prev and annual and cur["tag"]==prev["tag"]==annual["tag"]:
            out[k+"_ttm"]=annual["v"]+cur["v"]-prev["v"]
        else:out[k+"_ttm"]=None
        if cur and prev and cur["tag"]==prev["tag"]:
            out[k+"_ytd_change"]=cur["v"]-prev["v"]
        else:out[k+"_ytd_change"]=None
        # Quarter-only YoY changes: matching standalone 70-110d periods.
        qs={r["start"] for r in rr if r["end"]==end and 70<=(end-r["start"]).days<=110}
        q=None;qp=None
        if len(qs)==1:
            qstart=next(iter(qs));q=pick(rr,end,qstart)
            poss={(r["end"],r["start"]) for r in rr if 350<=(end-r["end"]).days<=380 and 350<=(qstart-r["start"]).days<=380 and abs((end-qstart).days-(r["end"]-r["start"]).days)<=7}
            if len(poss)==1:
                pe,ps=next(iter(poss));qp=pick(rr,pe,ps)
        fields[k].update(quarter=q,prior_quarter=qp)
        out[k+"_quarter_yoy_change"]=q["v"]-qp["v"] if q and qp and q["tag"]==qp["tag"] else None
    for f in fields.values():
        for r in f.values():
            if r:assert r["filed"]<cut and r["end"]<=r["filed"]
    return dict(annual_end=annual_end,interim_end=end,fields=fields,factors=out)
def tests():
    def rec(s,e,f,v):return dict(start=s,end=e,filed=f,val=v,form="10-Q",accn=f)
    d={"facts":{"us-gaap":{"NetIncomeLoss":{"units":{"USD":[rec("2020-01-01","2020-09-30","2020-11-01",9),rec("2019-01-01","2019-09-30","2019-11-01",6),rec("2020-01-01","2020-09-30","2021-02-01",90)]}}}}}
    a=quarterly_rows(d,("NetIncomeLoss",),date(2020,12,31));c,p=paired(a,date(2020,9,30),date(2020,1,1),date(2019,1,1));assert c["v"]==9 and p["v"]==6
    assert len(a)==2
    print("PASS exact fiscal YTD matching and future filing exclusion")
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",required=True);p.add_argument("--shard",type=int,required=True);a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True);tests()
    rows=[]
    for i in range(4):
        j=json.loads(Path(f"evidence/slx13_panel_shard{i}.json").read_text())["result"]
        rows.extend(x for x in j["rows"] if x["year"] in (2020,2024) and x["cik"] and int(x["cik"])%2==a.shard)
    got=[];access=[]
    for c in sorted({x["cik"] for x in rows}):
        try:
            raw=get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c}.json");doc=json.loads(raw);assert int(doc["cik"])==int(c)
            access.append(dict(cik=c,status="OK",sha256=hashlib.sha256(raw).hexdigest()))
            for x in rows:
                if x["cik"]==c:got.append(dict(ticker=x["ticker"],date=x["date"],cik=c,data=extract_q(doc,date.fromisoformat(x["date"]))))
        except Exception as e:access.append(dict(cik=c,status="BLOCKED",error=str(e)))
        time.sleep(.85)
    result=dict(shard=a.shard,access=access,rows=got,n=len(rows),limits=["Two fixed pilot years; no factor return test. TTM is FY + current YTD - comparable prior YTD; strict tags, exact fiscal start. Quarter cash flow often not directly reported; no cumulative subtraction in this pilot. No quarterly acceleration claimed yet."])
    (out/"slx14b.json").write_text(json.dumps(result,indent=2,default=str));summary=dict(shard=a.shard,n=len(rows),access=access,coverage={y:{k:sum(x["date"].startswith(y) and x["data"] is not None and x["data"]["factors"].get(k) is not None for x in got) for k in ("income_ttm","revenue_ttm","ocf_ttm","income_ytd_change","revenue_ytd_change","ocf_ytd_change","income_quarter_yoy_change","revenue_quarter_yoy_change")} for y in ("2020","2024")},by_year={y:sum(x["date"].startswith(y) for x in rows) for y in ("2020","2024")},limits=result["limits"])
    print("SLX14B_RESULT "+json.dumps(summary,separators=(",",":"),default=str),flush=True)
if __name__=="__main__":main()
