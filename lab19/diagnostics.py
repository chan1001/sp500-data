"""Post-computation audit on sealed results only; no price/SEC download."""
import gzip,json,math
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04b3b4 import bootstrap
base=Path("lab19/results")
j=json.loads((base/"result.json").read_text())
nav=pd.read_csv(base/"nav.csv.gz",index_col=0,parse_dates=True)
proof=json.loads(gzip.decompress((base/"identity_proofs.json.gz").read_bytes()))
eligible=[r for r in proof if r["stable"] and r["agrees"]]
assert len(eligible)==6696
age={str(k):sum(a<r["age"]<=b for r in eligible) for k,a,b in [("1-92",0,92),("93-180",92,180),("181-270",180,270),("271-365",270,365)]}
pin_cik=sum(any(str(x).strip().isdigit() and int(x)==int(r["prior_cik"]) for x in r["pin_cik"]) for r in eligible)
pin_figi=sum(r["sec_id"] in r["pin_sec_id"] for r in eligible)
def calc(model,control,scenario,active):
    x=nav[model+"__"+scenario];y=nav[control+"__"+scenario]
    rr=np.log(x/y).diff().dropna();annual=rr.groupby(rr.index.year).sum()
    selected=annual.loc[[int(z)+1 for z in active]]
    m=np.log(x/y).resample("ME").last().diff().dropna()
    ci=next(z for z in bootstrap(m) if z["block"]==12)
    return dict(model=model,control=control,scenario=scenario,active_years=len(selected),full_annual_log=float(annual.mean()),active_annual_log=float(selected.mean()) if len(selected) else None,active_wins=int((selected>1e-10).sum()),active_losses=int((selected< -1e-10).sum()),year2019_log=float(annual.loc[2019]),ci12=[ci["lo"],ci["hi"]])
results=[]
for f in ("margin","profit","cash_assets"):
    for tier in ("broad","prior365"):
        active=[r["year"] for r in j["coverage"] if r["year"]<=2024 and r[f+"_"+tier]["active"]]
        for scenario in ("primary","cost30","unresolved_zero"):
            for name in (f+"_"+tier,f+"_blend_"+tier):
                for prefix in ("","mix_"):
                    results.append(calc(prefix+name,prefix+f+"_mom_"+tier,scenario,active))
res=dict(age=age,pin_cik=pin_cik,pin_figi=pin_figi,n=len(eligible),results=results,limits=["Post-result diagnostic, not independent validation. Pins are original input fields but their vintage is not independently certified. Active-year log differences retain carryover and annual rebalance effects. Bootstrap across full monthly series, including fallback periods."])
Path("lab19/diagnostics.json").write_text(json.dumps(res,indent=2,allow_nan=False))
print("SLX19_DIAG "+json.dumps(res,separators=(",",":")),flush=True)
