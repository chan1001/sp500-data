"""SLX79 fixed selection x reserve funding diagnostic, legacy stock labels only."""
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
O=Path('lab79/results');O.mkdir(exist_ok=True)
tests()
root=Path(sys.argv[1])/'input'
dates,names,px,spy,m,h=load(root);s=dates.get_loc('2009-12-31');d=dates[s:];N=len(d)
ix={k:i for i,k in enumerate(names)}
with duckdb.connect() as db:
    db.read_parquet(str(root/'data/prices.parquet')).create_view('p')
    q=db.execute("select date,ticker,adj_close from p where ticker in ('GLD','IEF')").df().pivot(index='date',columns='ticker',values='adj_close').reindex(dates)
assert q.iloc[s-252:].gt(0).all().all()
gl=q.GLD.to_numpy();ief=q.IEF.to_numpy()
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
np.testing.assert_array_equal(gf['vote2'],ex.vote2.values)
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
ref42=pd.read_csv('lab42/results/nav.csv.gz',index_col=0,parse_dates=True)
ref78=pd.read_csv('lab78/results/nav.csv.gz',index_col=0,parse_dates=True)
assert np.array_equal(ref42.index.values,d.values) and np.array_equal(ref78.index.values,d.values)
spec={'constant':full*avg,'panic':panic}
reserve={'cash':(gl,np.zeros(N)),'bond':(ief,full),'gold':(gl,gf['vote2'])}
scens=[('primary',10,1.),('cost30',30,1.),('zero',10,0.)]
curves={};accounting={};parity={}
for sc,bp,rec in scens:
    for k in ('mom','dual'):
        prices,w,ve=arm(k)
        for mode,z in spec.items():
            for asset,(rp,frac) in reserve.items():
                key=k+'_'+mode+'_'+asset+'__'+sc
                val,st,_,_=allocate_verified(prices,rp[s:],w*z[:,None],frac,monthly,monthly,bp,rec,cash,verified=ve)
                oldv=None
                if asset=='cash':oldv=ref78[k+'_'+mode+'__'+sc].values
                elif k=='mom' and mode=='panic':oldv=ref42['mom_panic_'+{'gold':'dynamic','bond':'bond'}[asset]+'__'+sc].values
                if oldv is not None:
                    np.testing.assert_allclose(val,oldv,rtol=1e-10,atol=1e-7)
                    parity[key]=float(np.max(np.abs(val-oldv)))
                curves[key]=val;accounting[key]=st
    print('SLX79',sc,'parity and replay done',flush=True)
assert len(parity)==18 and len(curves)==36
nav=pd.DataFrame(curves,index=d);nav.to_csv(O/'nav.csv.gz',index_label='date',compression=dict(method='gzip',mtime=0))
r=nav.pct_change().iloc[1:];logs=np.log1p(r).groupby(r.index.year).sum()
assert len(logs)==16 and (nav>0).all().all()
metrics={}
for k in nav:
    z=nav[k];pre=r.loc[:'2023',k];last=r.loc['2024':,k]
    metrics[k]=dict(cagr=float((z.iloc[-1]/z.iloc[0])**(252/len(r))-1),mdd=float((z/z.cummax()-1).min()),vol=float(r[k].std()*np.sqrt(252)),return2022=float(np.expm1(logs.loc[2022,k])),pre2024_cagr=float(np.expm1(np.log1p(pre).sum()*252/len(pre))),recent_cagr=float(np.expm1(np.log1p(last).sum()*252/len(last))))
def contrast(typ,sc):
    def v(mode,asset):return logs['dual_'+mode+'_'+asset+'__'+sc]
    if typ=='gold_vs_bond_panic':return (v('panic','gold')-v('panic','bond')).values
    if typ=='gold_vs_bond_constant':return (v('constant','gold')-v('constant','bond')).values
    if typ=='funding_interaction':return ((v('panic','gold')-v('panic','cash'))-(v('constant','gold')-v('constant','cash'))).values
    raise ValueError(typ)
pairs=[]
for typ in ('gold_vs_bond_panic','gold_vs_bond_constant','funding_interaction'):
    x=contrast(typ,'primary')
    pairs.append(dict(test=typ,mean=float(x.mean()),early=float(x[:8].mean()),late=float(x[8:].mean()),drop2=float(np.sort(x)[:-2].mean()),wins=int((x>1e-12).sum()),p=sign(x),cost30=float(contrast(typ,'cost30').mean()),zero=float(contrast(typ,'zero').mean()),annual=x.tolist()))
for p,a in zip(pairs,holm([x['p'] for x in pairs])):
    p['holm']=float(a);p['numeric_gate']=bool(a<=.05 and min(p[k] for k in ('mean','early','late','drop2','cost30','zero'))>0)
attrib={}
for k in ('mom','dual'):
    for sc,_,_ in scens:
        v=lambda mode,asset:logs[k+'_'+mode+'_'+asset+'__'+sc]
        diffs={}
        for mode in spec:
            for asset in ('gold','bond'):
                x=v(mode,asset)-v(mode,'cash')
                diffs[mode+'_'+asset+'_vs_cash']=dict(mean=float(x.mean()),early=float(x.iloc[:8].mean()),late=float(x.iloc[8:].mean()),drop2=float(x.sort_values().iloc[:-2].mean()),pre2024=float(x.loc[:2023].mean()),recent=float(x.loc[2024:].mean()),wins=int((x>1e-12).sum()))
        for asset in reserve:
            diffs['panic_vs_constant_'+asset]=float((v('panic',asset)-v('constant',asset)).mean())
        attrib[k+'__'+sc]=diffs
logs.to_csv(O/'annual_log.csv')
(O/'summary.json').write_text(json.dumps(dict(status='SEEN_HISTORY_LEGACY_PRICE_LABELS',dates=N,avg_target=avg,half_days=int((panic==.5).sum()),parity=parity,metrics=metrics,pairs=pairs,attribution=attrib,accounting=accounting),indent=2,allow_nan=False)+'\n')
print('SLX79_RESULT',json.dumps(pairs),flush=True)
