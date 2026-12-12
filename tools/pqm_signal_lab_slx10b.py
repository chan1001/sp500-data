"""SLX10B: strict annual same-period PIT statement extraction and admission tests.
Known issuer pilot only. No current ticker map promoted to historical universe.
No return tests. Information cutoff strictly before formation date.
"""
import argparse,json,hashlib,time
from pathlib import Path
from datetime import date,timedelta
from pqm_signal_lab_slx09b import get,CANDIDATES
TAGS={"assets":("Assets",),"equity":("StockholdersEquity",),"income":("NetIncomeLoss",),"revenue":("RevenueFromContractWithCustomerExcludingAssessedTax","SalesRevenueNet","Revenues"),"gross":("GrossProfit",),"ocf":("NetCashProvidedByUsedInOperatingActivities",),"capex":("PaymentsToAcquirePropertyPlantAndEquipment",)}
def rows(doc,names,cut,instant):
    result={}
    for rank,tag in enumerate(names):
        for r in doc.get("facts",{}).get("us-gaap",{}).get(tag,{}).get("units",{}).get("USD",[]):
            if r.get("form") not in ("10-K","10-K/A") or not r.get("accn"):continue
            try:
                end=date.fromisoformat(r["end"]);filed=date.fromisoformat(r["filed"]);v=float(r["val"])
                if not end<=filed<cut:continue
                if instant:
                    if r.get("start"):continue
                    start=None
                else:
                    start=date.fromisoformat(r["start"])
                    if not 350<=(end-start).days<=380:continue
            except (KeyError,TypeError,ValueError):continue
            key=(end,start,filed,r["accn"],rank,tag)
            result.setdefault(key,set()).add(v)
    return [dict(end=k[0],start=k[1],filed=k[2],accn=k[3],rank=k[4],tag=k[5],v=next(iter(v))) for k,v in result.items() if len(v)==1]
def pick(rs,end,start=None):
    a=[r for r in rs if r["end"]==end and r["start"]==start]
    if not a:return None
    latest=max(r["filed"] for r in a);a=[r for r in a if r["filed"]==latest]
    rank=min(r["rank"] for r in a);a=[r for r in a if r["rank"]==rank]
    if len({r["v"] for r in a})!=1:return None
    return sorted(a,key=lambda x:x["accn"])[0]
def extract(doc,cut):
    rs={k:rows(doc,t,cut,k in ("assets","equity")) for k,t in TAGS.items()}
    # Select latest annual net-income fiscal period, not best-covered earlier period.
    a=[x for x in rs["income"] if (cut-x["end"]).days<=550]
    if not a:return None
    end=max(x["end"] for x in a);starts={x["start"] for x in a if x["end"]==end}
    if len(starts)!=1:return None
    start=next(iter(starts));cur={k:pick(v,end,None if k in ("assets","equity") else start) for k,v in rs.items()}
    # Require prior-year exact adjacent fiscal end and prior annual duration.
    pe=start-timedelta(days=1)
    prior={}
    for k,v in rs.items():
        if k in ("assets","equity"):prior[k]=pick(v,pe)
        else:
            ps={x["start"] for x in v if x["end"]==pe}
            prior[k]=pick(v,pe,next(iter(ps))) if len(ps)==1 else None
    def val(k,s=cur):return s[k]["v"] if s[k] else None
    def ratio(x,y):return x/y if x is not None and y is not None and y>0 else None
    def avg(x,y):return (x+y)/2 if x is not None and y is not None and min(x,y)>0 else None
    asset=avg(val("assets"),val("assets",prior));equity=avg(val("equity"),val("equity",prior))
    inc=val("income");ocf=val("ocf");cap=val("capex")
    rev=val("revenue");prev=val("revenue",prior)
    same_rev=cur["revenue"] and prior["revenue"] and cur["revenue"]["tag"]==prior["revenue"]["tag"]
    f=dict(roa=ratio(inc,asset),roe=ratio(inc,equity),gross_assets=ratio(val("gross"),asset),ocf_assets=ratio(ocf,asset),fcf_assets=ratio(ocf-cap,asset) if ocf is not None and cap is not None and cap>=0 else None,accrual_quality=ratio(ocf-inc,asset) if ocf is not None and inc is not None else None,revenue_growth=ratio(rev,prev)-1 if same_rev and ratio(rev,prev) is not None and rev>0 else None,asset_growth=ratio(val("assets"),val("assets",prior))-1 if ratio(val("assets"),val("assets",prior)) is not None else None)
    for r in list(cur.values())+list(prior.values()):
        if r:assert r["filed"]<cut and r["end"]<=r["filed"]
    return dict(period_end=end,start=start,prior_end=pe,fields=cur,prior=prior,factors=f)
def tests():
    def rec(end,filed,v,start=None):
        r=dict(end=end,filed=filed,val=v,accn=filed,form="10-K")
        if start:r["start"]=start
        return r
    d={"facts":{"us-gaap":{"NetIncomeLoss":{"units":{"USD":[rec("2019-12-31","2020-02-01",10,"2019-01-01"),rec("2019-12-31","2021-02-01",99,"2019-01-01")]}}, "Assets":{"units":{"USD":[rec("2019-12-31","2020-02-01",100),rec("2018-12-31","2019-02-01",80)]}}}}}
    a=extract(d,date(2020,12,30));assert a["fields"]["income"]["v"]==10 and abs(a["factors"]["roa"]-10/90)<1e-12
    b=extract(d,date(2021,2,1));assert b["fields"]["income"]["v"]==10
    c=extract(d,date(2021,2,2));assert c["fields"]["income"]["v"]==99
    print("PASS filing-time cutoff, future restatement exclusion, exact adjacent asset periods")
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True);tests()
    # Include deliberately delisted legal issuers as a separate pilot, not a universe claim.
    universe={**CANDIDATES,"LEH":"0000806085","S":"0000101830","TWTR":"0001418091","YHOO":"0001011006"}
    rows0=[];sources=[]
    for ticker,cik in universe.items():
        url=f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
        try:
            raw=get(url);doc=json.loads(raw);assert int(doc["cik"])==int(cik)
            sources.append(dict(ticker=ticker,cik=cik,name=doc.get("entityName"),status="OK",url=url,sha256=hashlib.sha256(raw).hexdigest()))
            for year in range(2009,2026):
                cut=date(year,12,30);z=extract(doc,cut)
                rows0.append(dict(ticker=ticker,cik=cik,cut=cut,data=z))
        except Exception as e:sources.append(dict(ticker=ticker,cik=cik,status="BLOCKED",error=str(e),url=url))
        time.sleep(.3)
    result=dict(sources=sources,rows=rows0,limits=["Pilot issuers, not an eligible historical universe. Current CIK aliases are not historical identity proof. Strict annual form, adjacent fiscal year endpoints, no quarter data, no ratio from future filings. Latest published observations can use different accessions for same fiscal period; no restatement knowledge after cutoff. No factor returns."])
    (out/"slx10b.json").write_text(json.dumps(result,indent=2,default=str))
    summary=dict(sources=sources,n=len(rows0),admitted=sum(x["data"] is not None for x in rows0),coverage={k:sum(x["data"] is not None and x["data"]["factors"][k] is not None for x in rows0) for k in ("roa","roe","gross_assets","ocf_assets","fcf_assets","accrual_quality","revenue_growth","asset_growth")},by_issuer={k:sum(x["ticker"]==k and x["data"] is not None for x in rows0) for k in universe},sample=[x for x in rows0 if x["ticker"]=="AAPL" and str(x["cut"]) in ("2010-12-30","2025-12-30")],limits=result["limits"])
    print("SLX10B_RESULT "+json.dumps(summary,separators=(",",":"),default=str),flush=True)
if __name__=="__main__":main()
