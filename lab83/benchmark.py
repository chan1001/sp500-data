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
O=Path('lab83/results');O.mkdir(parents=True,exist_ok=True);tests();selftest()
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
scenarios=[('primary',10,1.),('cost30',30,1.),('unresolved_zero',10,0.)]
curves={};rows=[];parity={}
for model,z in weights.items():
    for sc,bp,rec in scenarios:
        for mode,frac in [('cash',np.zeros(len(d))),('dynamic_vote',.5*flags['vote2'])]:
            v,st,_,_=allocate_verified(px[start:,cols],gp[start:],z,frac,annual,monthly,bp,rec,cash[start:],verified=verified)
            key=f'{model}__{mode}__{sc}';curves[key]=v
            if model=='LOCK':
                ref=old[f'actual__R35_{mode}__{sc}'].values
                np.testing.assert_allclose(v,ref,rtol=1e-11,atol=1e-6);parity[key]=float(np.max(abs(v-ref)))
            rows.append(dict(model=model,mode=mode,scenario=sc,**metric(v,spy[start:],d),mean_stock_target=float(z.sum(axis=1).mean()),**st))
# Common SPY archive, same original cost/recovery.
for sc,_,_ in scenarios:
    v=sl19['SPY__'+sc].values;curves['SPY__'+sc]=v;rows.append(dict(model='SPY',mode='none',scenario=sc,**metric(v,spy[start:],d)))
# Reconstruct archived GLD-only reserve sleeve plus whole-portfolio core10 capital split.
paths={'actual':gp[start:].copy()};n=len(d)-1;real=(paths['actual'][-1]/paths['actual'][0])**(252/n)-1
for key,target in [('flat',0.),('bear_drift',-.042691890473025795)]:
    paths[key]=paths['actual']*np.exp((np.log1p(target)-np.log1p(real))/252*np.arange(len(d)))
h=pd.read_csv('evidence/inputs/pink_sheet_gold_monthly_1971_2025.csv').set_index('Date').Price.loc['1979-12':'1995-12'];assert len(h)==193
lr=np.diff(np.log(h.to_numpy()));mo=d[1:].to_period('M');unique=mo.unique();assert len(unique)==192
steps=np.zeros(n)
for i,m0 in enumerate(unique):
    mask=mo==m0;steps[mask]=lr[i]/mask.sum()
paths['transplant_1980_1995']=gp[start]*np.r_[1.,np.exp(np.cumsum(steps))]
def combine(v,w,bp):
    w=np.array(w);u=w*10000.;out=[10000.]
    for i in range(1,len(d)):
        u*=np.array([x[i]/x[i-1] for x in v])
        if annual[i]:
            tot=u.sum();fee=bp/10000*np.abs(u-tot*w).sum();u=w*(tot-fee)
        out.append(u.sum())
    return np.array(out)
sleeves={'SPY':'SPY','price':'raw_all','cash_assets':'cash_assets_prior365','cash_blend':'cash_assets_blend_prior365','cash_margin':'margin_prior365'}
core={}
for path,g in paths.items():
    whole=gp.copy();whole[start:]=g;_,mon=daily_flags(whole,dates,start);np.testing.assert_array_equal(mon,monthly)
    for sc,bp,rec in scenarios if path=='actual' else scenarios[:2]:
        wg=np.ones((len(d),1));wg[0]=0
        gn,_,_,_=allocate_verified(g[:,None],g,wg,np.zeros(len(d)),np.zeros(len(d),bool),mon,bp,1.,cash[start:])
        r=old[f'{path}__R35_dynamic_vote__{sc}'].values
        for name,s in [('R35',None),*sleeves.items()]:
            v=combine([r,gn],[.9,.1],bp) if s is None else combine([r,sl19[s+'__'+sc].values,gn],[.675,.225,.10],bp)
            key=f'{path}__{name}_totalcore10__{sc}';ref=old[key].values
            np.testing.assert_allclose(v,ref,rtol=1e-11,atol=1e-6);core[key]=float(np.max(abs(v-ref)))
assert len(core)==54
pd.DataFrame(curves,index=d).to_csv(O/'benchmark_nav.csv.gz',compression='gzip')
pd.DataFrame(rows).to_csv(O/'benchmark_metrics.csv',index=False)
out=dict(status='HARMONIZED_MIRROR_TARGET_BENCHMARK_NOT_EXACT_OFFICIAL',date_first=str(d[0].date()),date_last=str(d[-1].date()),sessions=len(d)-1,hashes=hashes,baseline_parity=parity,whole_core_parity_count=len(core),whole_core_max_abs_error=max(core.values()),whole_core_parity=core,admission_counts={'full_hist':ch,'full_defer':cd,'fixture_seed_hist':cf},policy_diff_days=int(np.any(abs(fullhist-fulldef)>1e-12,axis=1).sum()),seed_diff_days=int(np.any(abs(fullhist-fixhist)>1e-12,axis=1).sum()),primary=[r for r in rows if r['scenario']=='primary'],limitations=['Frozen original requested targets, mirrored adjusted prices, not independent annual PIT selection or original fixture price parity.','Historical missing-admit and candidate missing-defer apply to mirror only; no VBIL live return claim.','RSI warmup uses all available mirror history; fixture-start alternative explicitly compared.','Initial 2010 NAV cash but admission state carried from earlier signals.','Archived GLD core paths reconstructed with original ledger and independent capital blend; no new weights.'])
(O/'benchmark_summary.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps({k:v for k,v in out.items() if k not in ('whole_core_parity','hashes')},indent=2))
