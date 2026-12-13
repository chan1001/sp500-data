"""SLX84: exploratory independent-capital grid; same sealed archived NAVs.
Reproduce the interactive JS calculation using Python. Run from repo root.
Not a new stock-level backtest, no frozen gate or official strategy changes.
"""
import itertools,json
from pathlib import Path
import numpy as np,pandas as pd
b=pd.read_csv('lab83/results/benchmark_nav.csv.gz',index_col=0,parse_dates=True)
s=pd.read_csv('lab19/results/nav.csv.gz',index_col=0,parse_dates=True)
assert np.array_equal(b.index.to_numpy(dtype='datetime64[ns]'),s.index.to_numpy(dtype='datetime64[ns]'))
d=b.index
assert len(d)==4025 and d[0]==pd.Timestamp('2009-12-31') and d[-1]==pd.Timestamp('2025-12-31') and d.is_unique and d.is_monotonic_increasing
for x in (b,s):assert x.columns.is_unique and np.isfinite(x.values).all() and (x.values>0).all()
annual=np.r_[False,d[1:].year!=d[:-1].year];assert annual.sum()==16
bases=['LOCK__cash','LOCK__dynamic_vote','RSI70_candidate_missing_defer__cash','RSI70_candidate_missing_defer__dynamic_vote']
sleeves=['SPY','raw_all','cash_assets_prior365','cash_assets_blend_prior365','margin_prior365','profit_prior365','cash_assets_mom_prior365','margin_mom_prior365','margin_blend_prior365','profit_mom_prior365','profit_blend_prior365']
weights=[0,.1,.2,.25,.3,.4,.5,.6,.75,1.]
scenarios=['primary','cost30','unresolved_zero']
periods={'full':(0,len(d)-1),'2010-19':(0,d.searchsorted('2020-01-01')-1),'2020-25':(d.searchsorted('2020-01-01')-1,len(d)-1),'2020-23':(d.searchsorted('2020-01-01')-1,d.searchsorted('2024-01-01')-1),'2024-25':(d.searchsorted('2024-01-01')-1,len(d)-1)}
def blend(v,w,bp):
    cap=np.array([1-w,w])*10000.;target=np.array([1-w,w]);out=[10000.];fee=0.
    for i in range(1,len(d)):
        cap*=v[i]/v[i-1]
        if annual[i]:
            total=cap.sum();f=bp/10000*np.abs(cap-total*target).sum();fee+=f;cap=(total-f)*target
        out.append(cap.sum())
    return np.array(out),fee
def metric(v):
    r=v[1:]/v[:-1]-1;n=len(r);cg=(v[-1]/v[0])**(252/n)-1;dd=np.min(v/np.maximum.accumulate(v)-1);vol=r.std(ddof=1)*np.sqrt(252)
    return dict(cagr=float(cg),mdd=float(dd),sharpe=float(r.mean()*252/vol) if vol else 0.,calmar=float(cg/-dd) if dd else 0.)
rows=[];nav={}
for a,k,w,sc in itertools.product(bases,sleeves,weights,scenarios):
    v,fee=blend(np.column_stack([b[a+'__'+sc],s[k+'__'+sc]]),w,30 if sc=='cost30' else 10)
    if w==0:np.testing.assert_allclose(v/10000,b[a+'__'+sc].values/b[a+'__'+sc].iloc[0],rtol=1e-11,atol=1e-10)
    if w==1:np.testing.assert_allclose(v/10000,s[k+'__'+sc].values/s[k+'__'+sc].iloc[0],rtol=1e-11,atol=1e-10)
    rows.append(dict(base=a,sleeve=k,weight=w,scenario=sc,transfer_fee=float(fee),**{p:metric(v[i:j+1]) for p,(i,j) in periods.items()}))
assert len(rows)==1320
out=Path('lab84/results');out.mkdir(exist_ok=True,parents=True)
(out/'grid.json').write_text(json.dumps(rows,indent=2,allow_nan=False)+'\n')
print('SLX84',len(rows),'configurations',len(d),'NAV dates')
