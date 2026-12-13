"""SLX77 research only. Run after sealed price preparation. No downloads."""
import json,sys
from pathlib import Path
import numpy as np,pandas as pd,duckdb
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_slx16 import allocate_verified,tests
from pqm_signal_lab_slx03c2 import cash_series
from pqm_signal_lab_slx07 import daily_flags
from phase import verified_events
from test_family import sign,holm
O=Path("lab77/results");O.mkdir(exist_ok=True)
def dump(name,obj):
    (O/name).write_text(json.dumps(obj,indent=2,allow_nan=False)+"\n")
def consensus(mom,dual):
    ranks=[{k:i+1 for i,k in enumerate(a)} for a in (mom,dual)]
    return sorted(set(mom)|set(dual),key=lambda k:(-sum(k in a for a in ranks),sum(a.get(k,13) for a in ranks),k))[:12]
def rank(x):return pd.Series(x).rank(pct=True).values
def top(b,k):return sorted(b.index,key=lambda i:(-b.at[i,k],i))[:12]
def scores(a,spywin,labels):
    # Reproduce SLX42 raw rank from trailing 252 daily log returns, then re-rank after residual eligibility.
    train,test=np.split(np.diff(np.log(a),axis=0),2)
    x,y=np.split(np.diff(np.log(spywin)),2);x=x-x.mean()
    e=test-y[:,None]*((x@train)/(x@x))
    b=pd.DataFrame({'mom':rank(np.diff(np.log(a[-253:]),axis=0).sum(0))},index=labels)
    b['res']=rank(e.sum(0)/e.std(0,ddof=1))
    b['dual']=.375*(b.mom+rank(test[-126:].sum(0)))+.25*b.res
    assert np.isfinite(b.values).all()
    return b
tests()
assert len(consensus(list("ABCDEFGHIJKL"),list("ABCDMNOPQRST")))==12
root=Path(sys.argv[1])/'input'
dates,names,px,spy,m,h=load(root);s=dates.get_loc("2009-12-31");d=dates[s:];N=len(d)
ix={k:i for i,k in enumerate(names)}
panel=pd.read_csv("lab31/results/panel.csv.gz",dtype={'cik':str}).set_index(['year','ticker'])
assert panel.index.is_unique and len(panel)==8503
old=json.load(open("lab42/results/picks.json"))['picks']
# Independent correction, including every archived selection arm.
audit=[]
for y,models in old.items():
    for k,ss in models.items():
        a=panel.loc[[(int(y)-1,t) for t in ss]]
        ok=a['prior'].eq(True)&a['unique'].eq(True)&a.cik.notna()
        audit.append(dict(year=int(y),arm=k,slots=len(a),linked=int(ok.sum())))
dump("identity_corrected.json",audit)
db=duckdb.connect();db.execute("set threads=2")
db.read_parquet(str(root/'data/prices.parquet')).create_view('p')
db.register('idx',pd.DataFrame({'ticker':names,'i':np.arange(len(names))}))
db.register('calendar',pd.DataFrame({'date':dates,'j':np.arange(len(dates))}))
r=db.execute("""select i,j,volume v,dense_rank() over(order by source) src from p join idx using(ticker) join calendar using(date)
where year(date)>=2009 and volume>0 and isfinite(volume) and stock_splits in (0,1) and source is not null and source!='carried-patch'""").fetchnumpy()
v=np.full(px.shape,np.nan);src=np.zeros(px.shape,dtype='int16')
v[r['j'],r['i']]=r['v'];src[r['j'],r['i']]=r['src'];del r
q=db.execute("select date,adj_close from p where ticker='GLD'").df()
gl=q.set_index('date').adj_close.reindex(dates).to_numpy();assert np.isfinite(gl[s:]).all()
gf,monthly=daily_flags(gl,dates,s);annual=monthly&(d.month==1)
cash=cash_series(dates,O)[0][s:];cash[0]=0
events=verified_events(dates,s,names)
picks={};original={};coverage=[]
for y in range(2009,2025):
    t=dates[dates.year==y][-1];j=dates.get_loc(t)
    ids=m[m.date==t].col_id.to_numpy(int)
    ids=ids[np.isfinite(px[j-252:j+1,ids]).all(0)]
    vol=v[j-62:j+1,ids];u=src[j-62:j+1,ids]
    ids=ids[np.isfinite(vol).all(0)&(u.min(0)==u.max(0))]
    # SLX42 ranks once over volume eligible names then again in residual eligible names.
    first=rank(np.diff(np.log(px[j-252:j+1,ids]),axis=0).sum(0))
    a=px[j-504:j+1,ids];ok=np.isfinite(a).all(0);a=a[:,ok];ids=ids[ok]
    labels=[names[i] for i in ids];b=scores(a,spy[j-504:j+1],labels)
    b['mom']=rank(first[ok])
    test=np.diff(np.log(a),axis=0)[252:]
    b['dual']=.375*(b.mom+rank(test[-126:].sum(0)))+.25*b.res
    original[y+1]={k:top(b,k) for k in ('mom','dual')}
    for k in original[y+1]:assert original[y+1][k]==old[str(y+1)][k],(y,k)
    f=panel.loc[[(y,t) for t in labels]]
    mask=(f['prior'].eq(True)&f['unique'].eq(True)&f.cik.notna()).to_numpy()
    assert not f.loc[mask,'cik'].duplicated().any()
    n=int(mask.sum());coverage.append(dict(year=y+1,eligible=len(ids),prior_unique=n,rate=n/len(ids)))
    if n>=.6*len(ids) and n>=12:
        z=scores(a[:,mask],spy[j-504:j+1],[t for t,yes in zip(labels,mask) if yes])
        mm,dd=top(z,'mom'),top(z,'dual')
        cc=consensus(mm,dd)
        picks[y+1]=dict(mom=mm,dual=dd,consensus=cc)
        assert len(cc)==12
dump("coverage.json",coverage)
dump("picks.json",picks)
if len(picks)!=16:
    dump("summary.json",dict(status="STOP_COVERAGE",coverage=coverage,pick_parity=True,performance_tests=0))
    print("STOP_COVERAGE",coverage,flush=True);sys.exit(0)
def simulate(picks,k,bp,recovery):
    tick=sorted({t for a in picks.values() for t in a[k]});pos={t:i for i,t in enumerate(tick)}
    w=np.zeros((N,len(tick)))
    for yr,a in picks.items():w[np.ix_(d.year==yr,[pos[t] for t in a[k]])]=1/12
    np.testing.assert_allclose(w[1:].sum(1),1)
    ve={}
    for i,t,r in events:
        if t in pos:ve.setdefault(i,[]).append((pos[t],r))
    val,st,_,_=allocate_verified(px[s:,[ix[t] for t in tick]],gl[s:],w,np.zeros(N),annual,monthly,bp,recovery,cash,verified=ve)
    return val,st
ref=pd.read_csv("lab42/results/nav.csv.gz",index_col=0,parse_dates=True)
assert np.array_equal(ref.index.values,d.values)
curves={};accounting={};parity={}
scens=[('primary',10,1.),('cost30',30,1.),('zero',10,0.)]
for sc,bp,rec in scens:
    for k in ('mom','dual'):
        v0,_=simulate(original,k,bp,rec);oldv=ref[k+'__'+sc].values
        np.testing.assert_allclose(v0,oldv,rtol=1e-10,atol=1e-7)
        parity[k+'__'+sc]=float(np.max(np.abs(v0-oldv)))
    for k in ('mom','dual','consensus'):
        v0,st=simulate(picks,k,bp,rec);curves[k+'__'+sc]=v0;accounting[k+'__'+sc]=st
    print('SLX77',sc,'done',flush=True)
nav=pd.DataFrame(curves,index=d);nav.to_csv(O/'nav.csv.gz',index_label='date',compression=dict(method='gzip',mtime=0))
r=nav.pct_change().iloc[1:];logs=np.log1p(r).groupby(r.index.year).sum()
assert len(logs)==16
metrics={}
for k in nav:
    z=nav[k];metrics[k]=dict(cagr=float((z.iloc[-1]/z.iloc[0])**(252/len(r))-1),mdd=float((z/z.cummax()-1).min()),vol=float(r[k].std()*np.sqrt(252)))
pairs=[]
for b in ('mom','dual'):
    x=(logs.consensus__primary-logs[b+'__primary']).values
    pairs.append(dict(base=b,mean=float(x.mean()),early=float(x[:8].mean()),late=float(x[8:].mean()),drop2=float(np.sort(x)[:-2].mean()),wins=int((x>1e-12).sum()),p=sign(x),cost30=float((logs.consensus__cost30-logs[b+'__cost30']).mean()),zero=float((logs.consensus__zero-logs[b+'__zero']).mean()),annual=x.tolist()))
for p,a in zip(pairs,holm([x['p'] for x in pairs])):
    p['holm']=float(a);p['numeric_gate']=bool(a<=.05 and min(p[k] for k in ('mean','early','late','drop2','cost30','zero'))>0)
dump('summary.json',dict(status='SEEN_HISTORY_ONLY',coverage=coverage,parity=parity,metrics=metrics,pairs=pairs,accounting=accounting))
print('SLX77_RESULT',json.dumps(pairs),flush=True)
