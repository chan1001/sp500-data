"""SLX09B data access probe, not a factor backtest. Public SEC CIK examples only."""
import argparse,hashlib,json,urllib.request,urllib.error,io,zipfile,csv,time
from pathlib import Path
from datetime import date
CANDIDATES={"AAPL":"0000320193","MSFT":"0000789019","JPM":"0000019617","XOM":"0000034088","WMT":"0000104169"}
TAGS=("Assets","StockholdersEquity","NetIncomeLoss","GrossProfit","RevenueFromContractWithCustomerExcludingAssessedTax","Revenues","SalesRevenueNet","NetCashProvidedByUsedInOperatingActivities")
def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"PQM public-data research","Accept-Encoding":"identity"}),timeout=20) as r:
        return r.read(100_000_001)
def fact(doc,tag,cutoff,instant):
    rr=doc.get("facts",{}).get("us-gaap",{}).get(tag,{}).get("units",{}).get("USD",[])
    rows=[]
    for r in rr:
        if r.get("form") not in ("10-K","10-K/A") or not r.get("accn"):continue
        try:
            end=date.fromisoformat(r["end"]);filed=date.fromisoformat(r["filed"]);v=float(r["val"])
            if not(end<=filed<=cutoff):continue
            if instant and r.get("start"):continue
            if not instant and not (350<=(end-date.fromisoformat(r["start"])).days<=380):continue
            if (cutoff-end).days>550:continue
            rows.append((end,filed,v,r["accn"]))
        except (KeyError,ValueError,TypeError):continue
    if not rows:return None
    key=max((x[0],x[1]) for x in rows);z=[x for x in rows if x[:2]==key]
    if len({x[2] for x in z})!=1:return None
    return dict(end=str(key[0]),filed=str(key[1]),value=z[0][2],accession=z[0][3])
def main():
    p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    res=dict(status="PROBE",companies=[],quarter={},limits=["Known current company CIKs only, not historical universe mapping. No factor returns. Financial fact extraction is annual and exact-period alignment is still required before ratio construction."])
    for ticker,cik in CANDIDATES.items():
        url=f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json";row=dict(ticker=ticker,cik=cik,url=url)
        try:
            raw=get(url);assert len(raw)<100_000_001;doc=json.loads(raw);assert int(doc["cik"])==int(cik)
            row.update(status="OK",sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw),samples={})
            for year in (2010,2015,2020,2025):
                cutoff=date(year,12,30)
                row["samples"][str(year)]={t:fact(doc,t,cutoff,t in ("Assets","StockholdersEquity")) for t in TAGS}
        except Exception as e:row.update(status="BLOCKED",error=str(e))
        res["companies"].append(row);time.sleep(.25)
    url="https://www.sec.gov/files/dera/data/financial-statement-data-sets/2015q1.zip"
    try:
        raw=get(url);assert len(raw)<100_000_001
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names={Path(x).name.lower():x for x in z.namelist()}
            assert "sub.txt" in names and "num.txt" in names
            headers={}
            for k in ("sub.txt","num.txt"):
                with z.open(names[k]) as f:headers[k]=f.readline().decode("utf-8-sig").strip().split("\t")
            assert {"adsh","cik","filed","form"}<=set(headers["sub.txt"]) and {"adsh","tag","ddate","qtrs","uom","value"}<=set(headers["num.txt"])
        res["quarter"]=dict(status="OK",url=url,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),headers=headers)
    except Exception as e:res["quarter"]=dict(status="BLOCKED",url=url,error=str(e))
    res["status"]="OK" if all(x["status"]=="OK" for x in res["companies"]) and res["quarter"]["status"]=="OK" else "PARTIAL_OR_BLOCKED"
    (out/"slx09b.json").write_text(json.dumps(res,indent=2))
    print("SLX09B_RESULT "+json.dumps(res,separators=(",",":")),flush=True)
if __name__=="__main__":main()
