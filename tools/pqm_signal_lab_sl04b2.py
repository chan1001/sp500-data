"""SL04B2: fixed, seen-sample diagnostics; no production strategy changes.
A: market regime attribution and pre-signal trend stratification.
B: finer beta control (regress paired cell returns on remaining exposure gaps).
C: annual-entry MA150 weight sensitivity and daily market gate attribution.
Not an R35 LOCK replay: no industry mapping, lock rotation or basket vol overlay.
"""
import argparse,hashlib,json
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load,outcome
from pqm_signal_lab_sl04b1 import augment,selections,calc,PANEL_SHA

def stats(x):
    a=np.asarray(x,float);a=a[np.isfinite(a)]
    return dict(n=len(a),mean=float(a.mean()) if len(a) else None,median=float(np.median(a)) if len(a) else None,positive=int((a>0).sum()))

def gate(dates,spy):
    s=pd.Series(spy,index=dates);ma=s.rolling(200).mean();months=dates.to_period("M")
    last=np.r_[months[1:]!=months[:-1],True];out=np.zeros(len(dates),bool);streak=0;active=False
    for i in range(len(dates)):
        if last[i]:
            active=bool(s.iloc[i]>ma.iloc[i]);streak=0
        elif active:
            streak=streak+1 if s.iloc[i]<.97*ma.iloc[i] else 0
            if streak>=3:active=False
        out[i]=active
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument("--root");p.add_argument("--panel");p.add_argument("--out");a=p.parse_args()
    assert hashlib.file_digest(open(a.panel,"rb"),"sha256").hexdigest()==PANEL_SHA
    panel=pd.read_csv(a.panel,parse_dates=["date"],float_precision="round_trip")
    assert len(panel)==156157 and panel.date.nunique()==313 and not panel.duplicated(["date","ticker"]).any()
    dates,names,px,spy,_,h=load(a.root)
    panel,err=augment(panel,dates,names,px,spy)
    signals=dates.to_series().groupby(dates.to_period("M")).max()
    ix={v:i for i,v in enumerate(names)};ma=pd.Series(spy).rolling(200).mean().to_numpy()
    on=gate(dates,spy);rows=[];daily=[];cells=[]
    for t,g0 in panel.groupby("date"):
        if t.month!=12:continue
        g=g0[np.isfinite(g0.resid)&np.isfinite(g0.beta)&np.isfinite(g0.vol)].copy()
        if len(g)<30 or len(g)/g0.universe.iloc[0]<.90 or not g.valid12.all():continue
        i=dates.get_loc(t);j=dates.get_loc(signals.loc[t.to_period("M")+12])+1
        market=spy[j]/spy[i+1]-1
        # Finer matching: three beta bins and volatility median within original raw rank band.
        for _,v in g[g.band<4].groupby("band"):
            for _,z in v.groupby(v.vol.gt(v.vol.median())):
                z=z.sort_values(["beta","ticker"]);bins=np.array_split(np.arange(len(z)),3)
                for ids in bins:
                    w=z.iloc[ids].sort_values(["resid","ticker"],ascending=[False,True]);n=len(w)//3
                    if n<1:continue
                    u,l=w.iloc[:n],w.iloc[-n:]
                    for mode in ("zero","stress"):
                        cells.append(dict(date=t,mode=mode,n=n,spread=outcome(u,12,mode).mean()-outcome(l,12,mode).mean(),beta=u.beta.mean()-l.beta.mean(),vol=u.vol.mean()-l.vol.mean()))
        models,_,_,_=selections(g)
        for model in ("raw6","resid_top30","low_beta","resid_global"):
            v=models[model];cols=[ix[k] for k in v.ticker];prices=px[i-149:i+1,cols]
            assert np.isfinite(prices).all()
            weight=np.where(prices[-1]>=prices.mean(axis=0),1.,.5)
            path=px[i+1:j+1,cols]
            # Complete-path attribution only, jointly complete tickers in each model.
            # A return t-1 close to t close is controlled by signal at t-2 close
            # (T+1 close execution); report selected stock-day returns, not NAV.
            good=np.isfinite(path[:-1])&np.isfinite(path[1:])
            rr=np.divide(path[1:],path[:-1],out=np.full_like(path[1:],np.nan),where=good)-1
            mask=on[i:j-1]
            assert len(mask)==len(rr)
            for risk in (True,False):
                sub=rr[mask==risk];finite=np.isfinite(sub)
                daily.append(dict(date=t,model=model,risk_on=risk,n=int(finite.sum()),possible=int(sub.size),avg=float(np.nanmean(sub)) if finite.any() else None))
            for mode in ("zero","stress"):
                r=outcome(v,12,mode)
                rows.append(dict(date=t,model=model,mode=mode,market=market,pre_on=bool(on[i]),pre_above=bool(spy[i]>ma[i]),ret=float(r.mean()),ma150_ret=float((r*weight).mean()),beta=float(v.beta.mean()),ma150_half=int((weight<1).sum()),risk_on_share=float(mask.mean())))
    d=pd.DataFrame(rows);c=pd.DataFrame(cells);dd=pd.DataFrame(daily)
    assert d.date.nunique()==25 and len(d)==25*4*2
    results=[]
    for mode,v in d.groupby("mode"):
        b=v[v.model=="raw6"].set_index("date")
        for model,w0 in v.groupby("model"):
            w=w0.set_index("date").sort_index();delta=w.ret-b.ret;adj=w.ma150_ret-b.ma150_ret
            groups={"all":np.ones(len(w),bool),"market_up":w.market>0,"market_down":w.market<=0,"market_strong_up":w.market>=.2,"pre_above_ma200":w.pre_above,"pre_below_ma200":~w.pre_above}
            regimes={k:dict(delta=stats(delta[m]),ma150_delta=stats(adj[m]),model_return=stats(w.ret[m]),market=stats(w.market[m])) for k,m in groups.items()}
            def capture(m):
                return float(w.ret[m].mean()/w.market[m].mean()) if m.sum() and abs(w.market[m].mean())>1e-10 else None
            results.append(dict(mode=mode,model=model,regimes=regimes,up_capture=capture(w.market>0),down_capture=capture(w.market<=0),
                cagr=float(np.prod(1+w.ret)**(1/len(w))-1),ma150_cagr=float(np.prod(1+w.ma150_ret)**(1/len(w))-1),ma150_half=int(w.ma150_half.sum()),beta=float(w.beta.mean())))
    # Each annual date is the unit of analysis; report remaining exposure gaps.
    match=[]
    for mode,v in c.groupby("mode"):
        by=v.groupby("date").apply(lambda x:pd.Series({k:np.average(x[k],weights=x.n) for k in ("spread","beta","vol")}),include_groups=False)
        match.append(dict(mode=mode,spread=stats(by.spread),beta_gap=stats(by.beta),vol_gap=stats(by.vol)))
    attr=[]
    for (model,risk),v in dd.groupby(["model","risk_on"]):
        q=v[v.n>0];attr.append(dict(model=model,risk_on=bool(risk),annual_mean_daily=stats(q.avg),stock_days=int(v.n.sum()),coverage=float(v.n.sum()/v.possible.sum()) if v.possible.sum() else None))
    r=dict(status="EXPLORATORY_SEEN_SAMPLE",input_hashes=h,panel_sha=PANEL_SHA,residual_recompute_error=err,selection=results,finer_match=match,daily_attribution=attr,limitations=["Forward up/down labels are descriptive, never trading inputs; annual capture ratios use arithmetic annual returns.","Finer matching reduces cell sizes and is not exact beta neutrality.","MA150 entry weight fixed for full year, cash zero; not monthly MA150 trading rule.","Daily attribution uses observed stock-day returns, excludes missing intervals, not portfolio NAV. Market gate approximate R3a market layer only, no LOCK, RSI, industry or vol overlay."])
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    d.to_csv(out/"sl04b2_annual.csv",index=False);c.to_csv(out/"sl04b2_cells.csv",index=False);dd.to_csv(out/"sl04b2_daily.csv",index=False)
    (out/"sl04b2.json").write_text(json.dumps(r,indent=2,allow_nan=False))
    print("SL04B2_RESULT "+json.dumps(r,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
