"""SLX31C fixed 8-issuer SEC availability pilot. No returns."""
import hashlib,json,math,time,urllib.error,collections
from pathlib import Path
from datetime import date
import pandas as pd
from pqm_signal_lab_slx09b import get
D=date.fromisoformat;cut=D("2018-12-31")
df=pd.read_csv("lab31/results/panel.csv.gz",dtype={"cik":str,"date":str,"ticker":str})
df=df[(df.date==str(cut)) & df.prior & df.unique & df.group.isin(["financial","nonfinancial"])].copy()
df["hash"]=df.cik.map(lambda x:hashlib.sha256(x.encode()).hexdigest())
sample=[]
for g in ("financial","nonfinancial"):
    for status in (False,True):
        z=df[(df.group==g)&(df.eligible==status)].sort_values("hash").head(2)
        assert len(z)==2
        sample.extend(z[["cik","ticker","group","eligible"]].to_dict("records"))
assert len({x["cik"] for x in sample})==8
tags={"repurchase":"PaymentsForRepurchaseOfCommonStock","issuance":"ProceedsFromIssuanceOfCommonStock","dividends":"PaymentsOfDividendsCommonStock","capex":"PaymentsToAcquirePropertyPlantAndEquipment","ocf":"NetCashProvidedByUsedInOperatingActivities","income":"NetIncomeLoss"}
def facts(doc,tag,instant):
    out=[]
    for r in doc.get("facts",{}).get("us-gaap",{}).get(tag,{}).get("units",{}).get("USD",[]):
        try:
            end=D(r["end"]);filed=D(r["filed"]);v=float(r["val"])
            if r.get("form")!="10-K" or not r.get("accn") or not end<=filed<cut or not math.isfinite(v):continue
            if instant:
                if r.get("start") or v<=0:continue
            elif not 349<=(end-D(r["start"])).days<=379:continue
            out.append(dict(end=str(end),filed=str(filed),value=v,accession=r["accn"],start=r.get("start")))
        except (TypeError,ValueError,KeyError):continue
    return out
def one(rr):
    vals={(x["start"],x["end"],x["filed"],x["value"],x["accession"]) for x in rr}
    return rr[0] if len(vals)==1 else None
def check(doc):
    a=facts(doc,"Assets",True)
    recent=[x for x in a if (cut-D(x["end"])).days<=550]
    if not recent:return {"asset_status":"no_recent_annual_asset","flows":{}}
    # Select newest fiscal end and latest filed pre-cutoff original annual report; ambiguous accession fails.
    key=max((x["end"],x["filed"]) for x in recent)
    now=one([x for x in recent if (x["end"],x["filed"])==key])
    if not now:return {"asset_status":"conflicting_current_asset","flows":{}}
    prior=one([x for x in a if x["accession"]==now["accession"] and x["filed"]==now["filed"] and 349<=(D(now["end"])-D(x["end"])).days<=379])
    flows={}
    for name,tag in tags.items():
        z=one([x for x in facts(doc,tag,False) if x["accession"]==now["accession"] and x["filed"]==now["filed"] and x["end"]==now["end"]])
        flows[name]={"tag":tag,"fact":z}
    starts={v["fact"]["start"] for v in flows.values() if v["fact"]}
    return {"asset_status":"paired_same_accession" if prior else "missing_or_conflicting_comparative","current":now,"prior":prior,"flows":flows,"observed_flow_starts":sorted(starts),"common_stock_cash_fields_complete":all(flows[n]["fact"] is not None for n in ("repurchase","issuance","dividends")) and len({flows[n]["fact"]["start"] for n in ("repurchase","issuance","dividends") if flows[n]["fact"]})==1}
results=[];stopped=False
for s in sample:
    url=f"https://data.sec.gov/api/xbrl/companyfacts/CIK{s['cik']}.json"
    row={**s,"url":url}
    if stopped:row["status"]="not_attempted_rate_guard"
    else:
        try:
            raw=get(url);assert len(raw)<100_000_001
            doc=json.loads(raw);assert int(doc["cik"])==int(s["cik"])
            row.update(status="ok",sha256=hashlib.sha256(raw).hexdigest(),**check(doc))
        except urllib.error.HTTPError as e:
            row.update(status="blocked",error=str(e));stopped=e.code in (403,429)
        except Exception as e:row.update(status="error",error=repr(e))
        time.sleep(1.8)
    results.append(row)
    print("PILOT",s["ticker"],row["status"],row.get("asset_status"),flush=True)
summary={"mode":"data_feasibility_only","anchor":str(cut),"results":results,"access_ok":sum(r["status"]=="ok" for r in results),"paired_assets":sum(r.get("asset_status")=="paired_same_accession" for r in results),"tag_counts":{name:sum(bool(r.get("flows",{}).get(name,{}).get("fact")) for r in results) for name in tags},"common_stock_cash_fields_complete":sum(bool(r.get("common_stock_cash_fields_complete")) for r in results),"limits":["Purposive 8 issuer sample, not representative or alpha evidence.","Current Companyfacts extraction constrained by filing date, not independent vintage snapshot or full identity proof.","No alternate tags or missing-as-zero; no market cap or actual shareholder yield.","Annual capex cash tag is not all investment."]}
Path("lab31/pilot.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n")
print("PILOT_SUMMARY",json.dumps({k:v for k,v in summary.items() if k!="results"}),flush=True)
