"""SLX25A: predeclared follow-up stability diagnostic on sealed SLX23/24 NAV.
No new selections; all data previously seen. Compare 12-1 and vote to stronger baselines.
"""
import json
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04b3b4 import bootstrap
def main():
    results=[]
    for n in (6,12,20):
        x=pd.read_csv(f"lab24/results/path_{n}/nav.csv.gz",index_col=0,parse_dates=True)
        y=pd.read_csv(f"lab23/results/neutral_{n}/nav.csv.gz",index_col=0,parse_dates=True)
        assert x.index.equals(y.index)
        for sc in ("primary","cost30","unresolved_zero"):
            for p in ("","mix_"):
                for model,base,source in (("dr_skipmonth","dual_res","path"),("dr_skipmonth","raw","path"),("skipmonth","raw","path"),("vote","raw","old"),("vote","raw_res","old"),("vote","dual_res","old")):
                    a=x if source=="path" else y
                    z=np.log(a[p+model+"__"+sc]/a[p+base+"__"+sc]);yr=z.diff().dropna().groupby(z.index[1:].year).sum()
                    assert len(yr)==16
                    mo=z.resample("ME").last()
                    ci=next(v for v in bootstrap(mo.diff().dropna()) if v["block"]==12) if sc=="primary" else None
                    def roll(h):
                        v=(mo-mo.shift(h)).dropna()*12/h
                        return [float((v>1e-12).mean()),float(v.median()),float(v.min())]
                    results.append(dict(n=n,model=p+model,base=p+base,scenario=sc,mean=float(yr.mean()),wins=int((yr>1e-12).sum()),loo_min=min(float(yr.drop(k).mean()) for k in yr.index),without_best2=float(yr.sort_values().iloc[:-2].mean()),early=float(yr.loc[2010:2016].mean()),late=float(yr.loc[2017:2025].mean()),pre2024=float(yr.loc[2010:2023].mean()),roll3=roll(36),roll5=roll(60),ci=[ci["lo"],ci["hi"]] if ci else None))
    out=dict(n=len(results),results=results,limits=["Diagnostic on already seen results, not new out-of-sample evidence. Leave-best-two-out is not an executable strategy. Overlapping rolling windows are dependent. Stress assumes zero recovery for unverified exits; no actual default claim."])
    Path("lab25/diagnostics.json").write_text(json.dumps(out,indent=2,allow_nan=False))
    print("SLX25A_RESULT "+json.dumps(out,separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
