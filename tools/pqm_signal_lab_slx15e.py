"""SLX15E: payout-aware sensitivity for annual and quarterly low-weight strategies.
Verified cash terms only; complex terms never presumed verified.
"""
import argparse,json
from pathlib import Path
from pqm_signal_lab_slx15_eval import load_annual,load_quarter,select,ANNUAL,QUARTER,mean,cagr
def main():
    p=argparse.ArgumentParser();p.add_argument("--annual",required=True);p.add_argument("--quarter",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    ev=json.loads(Path("evidence/slx15d_exit_audit_20261212.json").read_text())["result"]["rows"]
    verified=json.loads(Path("evidence/slx15d_primary_cash_terms_20261212.json").read_text())["cases"]
    cash={x["ticker"]:x for x in verified}
    direct={}
    for e in ev:
        if e["ticker"] in cash:
            q=cash[e["ticker"]]
            assert e["last"]==q["last"] and abs(e["raw_close"]-q["raw_close"])<1e-8
            direct[(e["date"],e["ticker"])]=q["payout_return"]
    assert len(direct)==6
    # Last-price baseline, six verified cash payout replacements, and adverse unresolved-event zero.
    def ret(r,scenario):
        k=(r["date"],r["ticker"])
        if k in direct and scenario!="last_mark":return direct[k]
        if scenario=="verified_plus_unresolved_zero" and r["missing_exit"]:return -1.
        return r["ret"] if r["ret"] is not None else 0.
    out=[]
    for mode,rows,factors in (("annual",load_annual(Path(a.annual)),ANNUAL),("quarter",load_quarter(Path(a.quarter)),QUARTER)):
        assert len(rows)==510
        for fac in factors:
          for tier in ("broad","strict"):
           for gate in (18,24):
            for weight in (.25,.10):
             groups=[]
             for y in range(2009,2025):
                a0=[r for r in rows if r["year"]==y]
                base=sorted(a0,key=lambda r:(-r["mom"],r["ticker"]))[:6]
                chosen,active,n=select(a0,fac,tier,weight,gate,"blend")
                groups.append((base,chosen,active))
             for sc in ("last_mark","verified_cash","verified_plus_unresolved_zero"):
                b=[mean([ret(r,sc) for r in base]) for base,_,_ in groups]
                z=[mean([ret(r,sc) for r in ch]) for _,ch,_ in groups]
                out.append(dict(mode=mode,factor=fac,tier=tier,gate=gate,weight=weight,scenario=sc,cagr=cagr(z),baseline=cagr(b),delta=mean([x-y for x,y in zip(z,b)]),active=sum(t for _,_,t in groups),verified_selected=sum((r["date"],r["ticker"]) in direct for _,ch,_ in groups for r in ch),verified_baseline=sum((r["date"],r["ticker"]) in direct for base,_,_ in groups for r in base)))
    res=dict(verified=len(direct),results=out,limits=["Six SEC primary cash-only terms applied, assumed immediate cash settlement, no interest. Remaining 11 events at last mark or zero adverse scenario, not actual recovery. No complex consideration admitted. Same annual snapshots and identity limitations."])
    p=Path(a.out);p.mkdir(parents=True,exist_ok=True);(p/"result.json").write_text(json.dumps(res,indent=2,allow_nan=False));print("SLX15E_RESULT "+json.dumps(res,separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
