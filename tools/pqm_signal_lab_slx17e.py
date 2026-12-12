"""SLX17E: diagnose 2018 revenue-tag discontinuity without changing backtest.
Deterministic 12-CIK sample with cash margin in 2017 and 2019 but missing 2018.
"""
import argparse,json,hashlib,time
from pathlib import Path
from datetime import date
from pqm_signal_lab_slx09b import get
from pqm_signal_lab_slx10b import TAGS,extract
from pqm_signal_lab_slx14b import extract_q,quarterly_rows,paired
from pqm_signal_lab_slx15 import extract_features
F="cash_ttm_margin_change"
def describe(x):
    if not x:return None
    return {k:str(x[k]) for k in ("tag","start","end","filed","accn","v")}
def main():
    p=argparse.ArgumentParser();p.add_argument("--panel",required=True);p.add_argument("--out",required=True);a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    rows=[r for i in range(8) for r in json.loads((Path(a.panel)/f"slx17a-{i}"/"panel.json").read_text())["rows"]]
    assert len(rows)==8503
    by={}
    for r in sorted(rows,key=lambda r:r["ticker"]):
        if r["cik"] and r["year"] in (2017,2018,2019):by.setdefault(r["cik"],{}).setdefault(r["year"],r)
    eligible=[c for c,v in sorted(by.items()) if set(v)=={2017,2018,2019} and v[2017]["change"][F] is not None and v[2019]["change"][F] is not None and v[2018]["change"][F] is None]
    sample=eligible[:12];outrows=[]
    for c in sample:
        row=dict(cik=c,ticker=by[c][2018]["ticker"],date=by[c][2018]["date"])
        try:
            raw=get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c}.json");doc=json.loads(raw);assert int(doc["cik"])==int(c)
            cut=date.fromisoformat(row["date"]);z=extract(doc,cut);q=extract_q(doc,cut);f,ev=extract_features(doc,cut)
            row.update(status="OK",sha256=hashlib.sha256(raw).hexdigest(),recomputed=f[F],annual=bool(z),interim=bool(q),fields={})
            if z:
                for k in ("revenue","ocf"):
                    entry={"annual":describe(z["fields"][k]),"prior_annual":describe(z["prior"][k])}
                    if q:
                        ff=q["fields"][k];cy,py=ff["current_ytd"],ff["previous_ytd"];pfy=z["prior"][k];ppy=None
                        if py and pfy:
                            rr=quarterly_rows(doc,TAGS[k],cut);_,ppy=paired(rr,py["end"],py["start"],pfy["start"])
                        entry.update(current_ytd=describe(cy),prior_ytd=describe(py),two_year_ytd=describe(ppy))
                    row["fields"][k]=entry
            missing=[];mismatch=[]
            for k,d in row["fields"].items():
                if any(v is None for v in d.values()):missing.append(k)
                elif len({v["tag"] for v in d.values()})>1:mismatch.append(k)
            row["missing_fields"]=missing;row["tag_mismatch"]=mismatch
        except Exception as e:row.update(status="BLOCKED",error=str(e))
        outrows.append(row);time.sleep(1.8)
    res=dict(eligible=len(eligible),sample_n=len(sample),rows=outrows,limits=["Purposive deterministic sample of 2018 discontinuity, not a random sample or full root cause count. No cross-tag values imputed. No changed backtest results."])
    (out/"result.json").write_text(json.dumps(res,indent=2));print("SLX17E_RESULT "+json.dumps(res,separators=(",",":")),flush=True)
if __name__=="__main__":main()
