import argparse,json
from pathlib import Path
import numpy as np,pandas as pd,duckdb
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_slx03c2 import cash_series
from pqm_signal_lab_slx07 import daily_flags,selftest
from pqm_signal_lab_slx16 import allocate_verified,tests
from pqm_signal_lab_sl04b3b4 import metric
p=argparse.ArgumentParser();p.add_argument('--root',required=True);a=p.parse_args()
O=Path('lab196/exact_output');O.mkdir(parents=True,exist_ok=True);tests();selftest()
dates,names,px,spy,m,hashes=load(a.root)
f,_=load_bridge('evidence/sl02b_frozen_state_bridge.json')
t,_=decode_targets('evidence/sl03b2_frozen_target_bridge.json','evidence/sl02b_frozen_state_bridge.json')
ds=dates[dates>=pd.Timestamp('1999-12-31')];assert np.array_equal(ds.values,f.index.values)
ix={k:i for i,k in enumerate(names)};cols=sorted({ix[k] for k in t.ticker});u={j:i for i,j in enumerate(cols)}
w=np.zeros((len(ds),len(cols)))
for r in t.itertuples(index=False):w[ds.get_loc(pd.Timestamp(r.date))+1,u[ix[r.ticker]]]=r.w
np.testing.assert_allclose(w[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],rtol=0,atol=1e-12)
# RSI archive convention: Wilder arithmetic seed after 14 consecutive changes,
# missing breaks recurrence, flat=50, guard prefix <16 rows. No future marks.
def rsi(p):
    z=np.full(p.shape,np.nan);n=p.shape[1];count=np.zeros(n,int);ag=np.zeros(n);al=np.zeros(n)
    for i in range(1,len(p)):
        valid=np.isfinite(p[i])&np.isfinite(p[i-1])&(p[i]>0)&(p[i-1]>0)
        count[~valid]=0;ag[~valid]=0;al[~valid]=0
        delta=np.where(valid,p[i]-p[i-1],0);g=np.maximum(delta,0);l=np.maximum(-delta,0)
        warm=valid&(count<14);smooth=valid&~warm
        ag[warm]+=g[warm];al[warm]+=l[warm];count[warm]+=1
        ready=warm&(count==14);ag[ready]/=14;al[ready]/=14
        ag[smooth]=(13*ag[smooth]+g[smooth])/14;al[smooth]=(13*al[smooth]+l[smooth])/14
        active=valid&(count>=14)
        zero=active&(al==0);z[i,zero]=np.where(ag[zero]==0,50,100)
        ok=active&~zero;z[i,ok]=100-100/(1+ag[ok]/al[ok])
    return z
# Full source history before fixture inception is retained for primary warmup.
# Fixture-start variant kept as diagnostic to make seed convention explicit.
start0=dates.get_loc(ds[0]);pfull=px[:,cols]
rfull=rsi(pfull)[start0:];rfixture=rsi(pfull[start0:]);rfixture[:15]=np.nan
def admit(base,signals,missing_defers):
    out=np.zeros_like(base);state=np.zeros(base.shape[1],bool);counts=dict(new_candidate_days=0,veto_days=0,unknown_days=0,release_days=0)
    for i in range(1,len(base)):
        desired=base[i]>1e-12;state[~desired]=False
        new=desired&~state;s=signals[i-1]
        known=np.isfinite(s);veto=known&(s>70)
        counts['new_candidate_days']+=int(new.sum());counts['veto_days']+=int((new&veto).sum());counts['unknown_days']+=int((new&~known).sum())
        allow=new&~veto&(known if missing_defers else np.ones(len(state),bool))
        counts['release_days']+=int(allow.sum());state|=allow;out[i]=base[i]*state
    assert np.all(out<=base+1e-12)
    return out,counts
# Synthetic checks: overbought pending, later admit, no RSI exit, clear on zero.
z=np.array([[0.],[1.],[1.],[1.],[0.],[1.]])
s=np.array([[71.],[70.],[99.],[50.],[np.nan],[0.]])
np.testing.assert_array_equal(admit(z,s,False)[0].ravel(),[0,0,1,1,0,1])
np.testing.assert_array_equal(admit(z,s,True)[0].ravel(),[0,0,1,1,0,0])
fullhist,ch=admit(w,rfull,False);fulldef,cd=admit(w,rfull,True)
fixhist,cf=admit(w,rfixture,False)
start=dates.get_loc(pd.Timestamp('2009-12-31'));d=dates[start:];cut=ds.get_loc(d[0])
assert len(d)==4025
weights={'LOCK':w[cut:].copy(),'RSI70_hist_missing_admit':fullhist[cut:].copy(),'RSI70_candidate_missing_defer':fulldef[cut:].copy(),'RSI70_fixture_seed_hist':fixhist[cut:].copy()}
for v in weights.values():v[0]=0
cash,cm=cash_series(dates,O);assert np.isfinite(cash[start-252:]).all()
with duckdb.connect(':memory:') as c:
    c.read_parquet(str(Path(a.root)/'data/prices.parquet')).create_view('p')
    q=c.execute("SELECT date,adj_close FROM p WHERE ticker='GLD' AND isfinite(adj_close) AND adj_close>0 AND coalesce(source,'')<>'carried-patch' ORDER BY date").df()
q.date=pd.to_datetime(q.date);assert q.date.is_unique;gp=q.set_index('date').adj_close.reindex(dates).to_numpy();assert np.isfinite(gp[start-252:]).all()
flags,monthly=daily_flags(gp,dates,start);annual=monthly&np.r_[False,d.month[:-1]==12]
assert annual.sum()==16
audit=json.load(open('evidence/slx15d_exit_audit_20261212.json'))['result']['rows']
terms=json.load(open('evidence/slx15d_primary_cash_terms_20261212.json'))['cases'];verified={}
for x in terms:
    e=next(r for r in audit if r['ticker']==x['ticker'] and r['last']==x['last']);j=ix[e['ticker']]
    if j in u:verified.setdefault(dates.get_loc(pd.Timestamp(e['gap']))-start,[]).append((u[j],x['cash']/x['raw_close']))
old=pd.read_csv('lab20/results/nav.csv.gz',index_col=0,parse_dates=True);sl19=pd.read_csv('lab19/results/nav.csv.gz',index_col=0,parse_dates=True)
for a0 in (old.index,sl19.index):
    np.testing.assert_array_equal(d.to_numpy(dtype='datetime64[ns]'),a0.to_numpy(dtype='datetime64[ns]'))
import urllib.request as web,hashlib
out=Path("lab198");diag=[]
def fetch(url):
    return web.urlopen(web.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=25).read()
idx=d.get_loc(pd.Timestamp('2018-12-31'))
for host in ['query1','query2']:
    try:
        url=f'https://{host}.finance.yahoo.com/v8/finance/chart/GLDM?period1=1530403200&period2=1767312000&interval=1d'
        data=fetch(url)
        v=json.loads(data)['chart']['result'][0]
        assert v['meta']['symbol']=='GLDM'
        h=pd.Series(v['indicators']['adjclose'][0]['adjclose'],index=pd.to_datetime(v['timestamp'],unit='s',utc=True).tz_convert('America/New_York').tz_localize(None).normalize()).reindex(d[idx:])
        assert h.notna().all() and (h>0).all()
        break
    except Exception as e:diag.append(str(e))
else:
    (out/'overlap.json').write_text(json.dumps(dict(errors=diag)))
    raise SystemExit()
g=gp[start:].copy();rr=np.corrcoef(np.diff(np.log(g[idx:])),np.diff(np.log(h.values)))[0,1]
assert rr>.97
res=dict(url=url,sha256=hashlib.sha256(data).hexdigest(),corr=rr,n=len(h),from_date=str(d[idx]),end=str(d[-1]),metrics={})
for mode in ['GLD','GLDM']:
    if mode=='GLDM':g[idx:]=g[idx]*h.values/h.iloc[0]
    for bp in (10,30):
        v,st,_,_=allocate_verified(px[start:,cols],g,weights['RSI70_candidate_missing_defer'],np.r_[0.,np.full(len(d)-1,.5)],annual,monthly,bp,1.,cash[start:],verified=verified)
        if mode=='GLD':
            ref=pd.read_csv('lab196/exact_output/nav.csv.gz')
            np.testing.assert_allclose(v,ref['RSI70_candidate_missing_defer__fixed_half__'+('primary' if bp==10 else 'cost30')],rtol=1e-10)
        x=v[idx:]
        res['metrics'][mode+str(bp)]=[100*((x[-1]/x[0])**(252/(len(x)-1))-1),100*min(x/np.maximum.accumulate(x)-1)]
(out/'overlap.json').write_text(json.dumps(res,indent=2))
