"""SLX17A: full historical SP500 PIT annual-anchor fundamental panel.
Preserve SLX16B identity candidates; no trading, no new identity claims.
SEC per-issuer request once; stop shard on rate-limit/denial, no retry/evasion.
"""
import argparse,json,hashlib,time,math,urllib.error
from datetime import date
from pathlib import Path
from pqm_signal_lab_slx09b import get
from pqm_signal_lab_slx15 import extract_features,tests,FEATURES
KEEP=("profit_ttm_change","cash_ttm_change","cash_ttm_margin_change","accrual_ttm_change","profit_q_accel","revenue_ttm_growth","annual_roa_change")
def main():
    p=argparse.ArgumentParser();p.add_argument("--identity",required=True);p.add_argument("--shard",type=int,required=True);p.add_argument("--out",required=True);a=p.parse_args();tests()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    rawid=Path(a.identity).read_bytes();rows=json.loads(rawid);assert len(rows)==8503 and len({(r["date"],r["ticker"]) for r in rows})==8503
    assert len({r["cik"] for r in rows if r["cik"]})==779
    panel=[dict(date=r["date"],year=int(r["date"][:4]),ticker=r["ticker"],rank=r["rank"],cik=r["cik"],level=r["level"],change={k:None for k in KEEP}) for r in rows if (int(r["cik"])%8 if r["cik"] else 0)==a.shard]
    access=[];audit=[];stopped=False
    for c in sorted({r["cik"] for r in panel if r["cik"]}):
        if stopped:
            access.append(dict(cik=c,status="NOT_ATTEMPTED_RATE_GUARD"));continue
        try:
            raw=get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c}.json");assert len(raw)<=100_000_000
            doc=json.loads(raw);assert int(doc["cik"])==int(c)
            access.append(dict(cik=c,status="OK",sha256=hashlib.sha256(raw).hexdigest()))
            for x in panel:
                if x["cik"]!=c:continue
                try:
                    vals,ev=extract_features(doc,date.fromisoformat(x["date"]))
                    x["change"]={k:vals[k] if vals[k] is not None and math.isfinite(vals[k]) else None for k in KEEP}
                    audit.append(dict(date=x["date"],ticker=x["ticker"],cik=c,evidence={k:v for k,v in ev.items() if k in KEEP}))
                except Exception as e:x["feature_error"]=str(e)
        except urllib.error.HTTPError as e:
            access.append(dict(cik=c,status="BLOCKED",error=str(e)))
            if e.code in (403,429):stopped=True
        except Exception as e:access.append(dict(cik=c,status="BLOCKED",error=str(e)))
        time.sleep(1.8)
    res=dict(shard=a.shard,identity_sha256=hashlib.sha256(rawid).hexdigest(),rows=panel,access=access)
    (out/"panel.json").write_text(json.dumps(res,separators=(",",":"),allow_nan=False))
    (out/"audit.json").write_text(json.dumps(audit,separators=(",",":"),default=str))
    summary=dict(shard=a.shard,n=len(panel),access=len(access),ok=sum(r["status"]=="OK" for r in access),stopped=stopped,not_attempted=sum(r["status"].startswith("NOT_ATTEMPTED") for r in access),errors=[r for r in access if r["status"]!="OK"],feature_errors=sum("feature_error" in r for r in panel),coverage={k:sum(r["change"][k] is not None for r in panel) for k in KEEP})
    print("SLX17A_RESULT "+json.dumps(summary,separators=(",",":")),flush=True)
if __name__=="__main__":main()
