"""SLX24B: fixed path-quality signals, no financial inputs or future prices."""
import argparse,json,sys
from pathlib import Path
import numpy as np,pandas as pd
sys.path.insert(0,str(Path("lab22b").resolve()))
from residual import score
from pqm_signal_lab_slx14a import rank
from pqm_signal_lab_sl04b3b4 import bootstrap
FEATURES=("updays","diffusion","smooth","nearhigh","underwater","reversal","skipmonth")
def features(p):
    assert len(p)==253 and np.isfinite(p).all() and (p>0).all()
    z=np.log(p);r=np.diff(z);pos=np.sort(np.maximum(r,0));t=np.arange(len(z));t=t-t.mean()
    b=float(t@(z-z.mean())/(t@t));fit=b*t+z.mean();den=float(((z-z.mean())**2).sum())
    dd=z-np.maximum.accumulate(z)
    return dict(updays=float((r>0).mean()),diffusion=float(1-pos[-5:].sum()/pos.sum()) if pos.sum()>0 else 0.,smooth=float(np.sign(b)*max(0,1-((z-fit)**2).sum()/den)) if den>0 else 0.,nearhigh=float(z[-1]-z.max()),underwater=float(dd.mean()),reversal=float(-r[-21:].sum()),skipmonth=float(z[-22]-z[0]))
def enrich(a,j,px,spy,ix):
    mr=np.diff(np.log(spy[j-504:j+1]))
    for r in a:
        p=px[j-504:j+1,ix[r["ticker"]]]
        if not np.isfinite(p).all() or not (p>0).all():continue
        z=np.diff(np.log(p));v=score(z[:252],z[252:],mr[:252,None],mr[252:,None])
        if v is None:continue
        r.update(res=v,mom6=float(p[-1]/p[-127]-1),**features(p[-253:]))
def selector(a,tier):
    n=int(tier);pool=[r for r in a if "res" in r]
    assert len(pool)>=.6*len(a)
    m=rank(pool,lambda r:r["mom"]);s=rank(pool,lambda r:r["mom6"]);e=rank(pool,lambda r:r["res"])
    d={k:(m[k]+s[k])/2 for k in m};dr={k:.75*d[k]+.25*e[k] for k in m}
    q={f:rank(pool,lambda r:r[f]) for f in FEATURES}
    composite={k:sum(q[f][k] for f in ("updays","diffusion","smooth","underwater"))/4 for k in m}
    sc={"raw":m,"dual_res":dr,"skipmonth":q["skipmonth"],"path_quality":composite}
    for f in FEATURES:sc["dr_"+f]={k:.75*dr[k]+.25*q[f][k] for k in m}
    sc["dr_path"]={k:.75*dr[k]+.25*composite[k] for k in m}
    sc["raw_path"]={k:.75*m[k]+.25*composite[k] for k in m}
    # Restrict the 52-week-high alternative to high absolute momentum via blend.
    sc["raw_high"]={k:.75*m[k]+.25*q["nearhigh"][k] for k in m}
    out={"SPY":["SPY"],**{k:sorted(m,key=lambda t:(-v[t],-d[t],t))[:n] for k,v in sc.items()}}
    cor={f:float(pd.Series(dr).corr(pd.Series(v))) for f,v in q.items()}
    return out,dict(n=len(a),eligible=len(pool),corr=cor)
def tests():
    a=np.exp(np.linspace(0,.5,253));b=np.r_[np.ones(252),np.exp(.5)]
    x,y=features(a),features(b)
    for k in ("updays","diffusion","smooth"):assert x[k]>y[k],(k,x,y)
    assert x["nearhigh"]==y["nearhigh"]==0
    assert np.isclose(x["reversal"],-.5*21/252)
    print("PASS path score direction and fixed 21-session lag")
def main():
    sys.path.insert(0,str(Path("lab24").resolve()))
    from engine_adapter import run
    p=argparse.ArgumentParser();p.add_argument("--work",required=True);p.add_argument("--out",required=True);p.add_argument("--tier",required=True);a=p.parse_args();tests()
    w=Path(a.work);out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    args=argparse.Namespace(panel=str(w/"clean"),root=str(w/"input"),bridge="evidence/sl02b_frozen_state_bridge.json",targets="evidence/sl03b2_frozen_target_bridge.json",out=str(out),tier=a.tier)
    result=run(args,selector)
    nav=pd.read_csv(out/"nav.csv.gz",index_col=0,parse_dates=True)
    old=pd.read_csv(Path("lab23/results")/("neutral_"+a.tier)/"nav.csv.gz",index_col=0,parse_dates=True)
    assert nav.index.equals(old.index)
    parity={}
    for k in ("raw","dual_res","R35","SPY"):
        for sc in ("primary","cost30","unresolved_zero"):
            c=k+"__"+sc;np.testing.assert_allclose(nav[c],old[c],rtol=1e-12,atol=1e-7);parity[c]=float(abs(nav[c]-old[c]).max())
    pairs=[]
    for k in result["coverage"][0]["picks"]:
        if k in ("SPY","raw","dual_res"):continue
        b="raw" if k in ("skipmonth","path_quality","raw_path","raw_high") else "dual_res"
        for prefix in ("","mix_"):
            for sc in ("primary","cost30","unresolved_zero"):
                m=prefix+k;c=prefix+b;z=np.log(nav[m+"__"+sc]/nav[c+"__"+sc]);yr=z.diff().dropna().groupby(z.index[1:].year).sum()
                ci=next(t for t in bootstrap(z.resample("ME").last().diff().dropna()) if t["block"]==12) if sc=="primary" else None
                pairs.append(dict(model=m,base=c,scenario=sc,log=float(yr.mean()),wins=int((yr>1e-12).sum()),losses=int((yr< -1e-12).sum()),ci=[ci["lo"],ci["hi"]] if ci else None))
    result.update(parity=parity,matched=pairs,limits=["All 2010-25 seen, fixed weights; same residual-eligible universe as SLX23, no Top30 prefilter. Diffusion = one minus largest five positive daily log returns fraction of total positive log returns; not actual overnight gap. Smooth = signed log trend R-squared. Underwater = mean daily log drawdown from prior running high, not recovery duration. Nearhigh on adjusted close, not intraday high. Reversal = negative 21-session return; skipmonth=12-1 approximate 231 sessions. Path composite uses four ranks. No financial factors or new data, no exact R35 RSI70. Six verified cash exits only; others last mark or zero. No tax or independent OOS."])
    (out/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX24B_RESULT "+json.dumps(dict(tier=a.tier,parity=parity,coverage=[{k:v for k,v in r.items() if k!="picks"} for r in result["coverage"]],metrics=[dict(model=r["model"],scenario=r["scenario"],full=r["periods"]["full"],pre=r["periods"]["pre2024"]["cagr"],missing=r.get("missing_events")) for r in result["metrics"]],pairs=pairs),separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
