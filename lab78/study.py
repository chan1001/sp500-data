"""SLX78 fixed selection x risk diagnostic, legacy stock labels only."""
import sys,json
from pathlib import Path
import numpy as np,pandas as pd,duckdb
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_slx16 import allocate_verified,tests
from pqm_signal_lab_slx03c2 import cash_series
from pqm_signal_lab_slx07 import daily_flags
from phase import verified_events
from breadth import build
from test_family import sign,holm
O=Path('lab78/results');O.mkdir(exist_ok=True)
tests()
root=Path(sys.argv[1])/'input'
dates,names,px,spy,m,h=load(root);s=dates.get_loc('2009-12-31');d=dates[s:];N=len(d)
ix={k:i for i,k in enumerate(names)}
with duckdb.connect() as db:
    db.read_parquet(str(root/'data/prices.parquet')).create_view('p')
    q=db.execute("select date,ticker,adj_close from p where ticker in ('GLD','IEF')").df().pivot(index='date',columns='ticker',values='adj_close').reindex(dates)
assert q.iloc[s-252:].gt(0).all().all()
gl=q.GLD.to_numpy()
gf,monthly=daily_flags(gl,dates,s);annual=monthly&(d.month==1)
bread,mon,br=build(dates,px,spy,m,s)
np.testing.assert_array_equal(mon,monthly)
q=pd.read_csv('lab34/results/formations.csv',index_col=0,parse_dates=True)
assert np.array_equal(q.index.values,d[np.flatnonzero(mon)-1].values) and len(q)==192
assert np.array_equal(q.ma200.to_numpy(),np.array([r['spy200'] for r in br]))
positive=np.array([spy[j]>spy[j-21] for j in np.flatnonzero(monthly)+s-1])
weak=np.array([r['breadth_vote']<1 for r in br])
weight=1.;a=[]
for i in range(len(q)):
    if q.ma200.iloc[i] or (q.vix_inversion.iloc[i] and positive[i]):weight=1.
    elif weak[i]:weight=.5
    a.append(weight)
z=np.zeros(N);z[monthly]=a
panic=pd.Series(z).replace(0,np.nan).ffill().fillna(0).values
ex=pd.read_csv('lab42/results/exposure.csv',parse_dates=['date'])
assert np.array_equal(ex.date.values,d.values)
np.testing.assert_array_equal(panic,ex.panic.values)
full=np.r_[0.,np.ones(N-1)];avg=float(panic[1:].mean())
cash=cash_series(dates,O)[0][s:];cash[0]=0
events=verified_events(dates,s,names)
picks=json.load(open('lab42/results/picks.json'))['picks']
assert list(map(int,picks))==list(range(2010,2026))
def arm(k):
    assert all(len(a[k])==len(set(a[k]))==12 for a in picks.values())
    tick=sorted({t for a in picks.values() for t in a[k]});pos={t:i for i,t in enumerate(tick)}
    w=np.zeros((N,len(tick)))
    for yr,a in picks.items():w[np.ix_(d.year==int(yr),[pos[t] for t in a[k]])]=1/12
    np.testing.assert_allclose(w[1:].sum(1),1)
    ve={}
    for i,t,r in events:
        if t in pos:ve.setdefault(i,[]).append((pos[t],r))
    return px[s:,[ix[t] for t in tick]],w,ve
ref=pd.read_csv('lab42/results/nav.csv.gz',index_col=0,parse_dates=True)
assert np.array_equal(ref.index.values,d.values)
spec={'annual':(full,annual),'monthly':(full,monthly),'constant':(full*avg,monthly),'panic':(panic,monthly)}
scens=[('primary',10,1.),('cost30',30,1.),('zero',10,0.)]
curves={};accounting={};parity={}
for sc,bp,rec in scens:
    for k in ('mom','dual'):
        prices,w,ve=arm(k)
        for mode,(z,force) in spec.items():
            key=k+'_'+mode+'__'+sc
            val,st,_,_=allocate_verified(prices,gl[s:],w*z[:,None],np.zeros(N),force,monthly,bp,rec,cash,verified=ve)
            old=None
            if mode=='annual':old=k
            elif k=='mom':old={'monthly':'mom_monthly','constant':'mom_const_panic','panic':'mom_panic'}[mode]
            if old:
                oldv=ref[old+'__'+sc].values
                np.testing.assert_allclose(val,oldv,rtol=1e-10,atol=1e-7)
                parity[key]=float(np.max(np.abs(val-oldv)))
            curves[key]=val;accounting[key]=st
    print('SLX78',sc,'parity and replay done',flush=True)
assert len(parity)==15
nav=pd.DataFrame(curves,index=d);nav.to_csv(O/'nav.csv.gz',index_label='date',compression=dict(method='gzip',mtime=0))
r=nav.pct_change().iloc[1:];logs=np.log1p(r).groupby(r.index.year).sum()
assert len(logs)==16 and (nav>0).all().all()
metrics={}
for k in nav:
    z=nav[k];metrics[k]=dict(cagr=float((z.iloc[-1]/z.iloc[0])**(252/len(r))-1),mdd=float((z/z.cummax()-1).min()),vol=float(r[k].std()*np.sqrt(252)),return2022=float(np.expm1(logs.loc[2022,k])))
def contrast(typ,sc):
    a=logs['dual_panic__'+sc]-logs['dual_constant__'+sc]
    b=logs['mom_panic__'+sc]-logs['mom_constant__'+sc]
    return (a if typ=='dual_timing' else a-b).values
pairs=[]
for typ in ('dual_timing','interaction'):
    x=contrast(typ,'primary')
    pairs.append(dict(test=typ,mean=float(x.mean()),early=float(x[:8].mean()),late=float(x[8:].mean()),drop2=float(np.sort(x)[:-2].mean()),wins=int((x>1e-12).sum()),p=sign(x),cost30=float(contrast(typ,'cost30').mean()),zero=float(contrast(typ,'zero').mean()),annual=x.tolist()))
for p,a in zip(pairs,holm([x['p'] for x in pairs])):
    p['holm']=float(a);p['numeric_gate']=bool(a<=.05 and min(p[k] for k in ('mean','early','late','drop2','cost30','zero'))>0)
attrib={}
for k in ('mom','dual'):
    for sc,_,_ in scens:
        x=lambda mode:logs[k+'_'+mode+'__'+sc]
        attrib[k+'__'+sc]={label:float(v.mean()) for label,v in [('rebalance',x('monthly')-x('annual')),('exposure',x('constant')-x('monthly')),('timing',x('panic')-x('constant')),('total',x('panic')-x('annual'))]}
        assert abs(sum(attrib[k+'__'+sc][a] for a in ('rebalance','exposure','timing'))-attrib[k+'__'+sc]['total'])<1e-12
logs.to_csv(O/'annual_log.csv')
(O/'summary.json').write_text(json.dumps(dict(status='SEEN_HISTORY_LEGACY_PRICE_LABELS',dates=N,avg_target=avg,half_days=int((panic==.5).sum()),parity=parity,metrics=metrics,pairs=pairs,attribution=attrib,accounting=accounting),indent=2,allow_nan=False)+'\n')
print('SLX78_RESULT',json.dumps(pairs),flush=True)
