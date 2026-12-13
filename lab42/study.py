"""Frozen SLX42 batch. Run at root via check.sh, no downloads."""
import sys,math,hashlib,json,zipfile
from pathlib import Path
import numpy as np,pandas as pd,duckdb
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_slx16 import allocate_verified,tests
from pqm_signal_lab_slx03c2 import cash_series
from pqm_signal_lab_slx07 import daily_flags
from pqm_signal_lab_slx17b import combine
from phase import verified_events
from breadth import build
from test_family import holm,sign
P=Path('lab42'); O=P/'results';O.mkdir(exist_ok=True)
def save(name,x):
    x.to_csv(O/(name+'.csv'),float_format='%.10g',index=False)
tests()
root=Path(sys.argv[1])/'input'
dates,names,px,spy,m,h=load(root)
s=dates.get_loc('2009-12-31');d=dates[s:];N=len(d)
cash=cash_series(dates,O)[0][s:];cash[0]=0
ix={k:i for i,k in enumerate(names)}
db=duckdb.connect();db.execute("set threads=2")
db.read_parquet(str(root/'data/prices.parquet')).create_view('p')
db.register('idx',pd.DataFrame({'ticker':names,'i':np.arange(len(names))}))
db.register('calendar',pd.DataFrame({'date':dates,'j':np.arange(len(dates))}))
r=db.execute("""select i,j,volume v,dense_rank() over(order by source) src from p join idx using(ticker) join calendar using(date)
where year(date)>=2009 and volume>0 and isfinite(volume) and stock_splits in (0,1) and source is not null and source!='carried-patch'""").fetchnumpy()
v=np.full(px.shape,np.nan,dtype=float);src=np.zeros(px.shape,dtype='int16')
v[r['j'],r['i']]=r['v'];src[r['j'],r['i']]=r['src'];del r
fund=db.execute("select date,ticker,adj_close from p where ticker in ('GLD','IEF')").df().pivot(index='date',columns='ticker',values='adj_close').reindex(dates)
assert fund.iloc[s-252:].gt(0).all().all()
gl=fund.GLD.to_numpy();ief=fund.IEF.to_numpy()[s:]
gf,monthly=daily_flags(gl,dates,s);annual=monthly&(d.month==1)
bread,mon,br=build(dates,px,spy,m,s);assert np.array_equal(monthly,mon)
q=pd.read_csv('lab34/results/formations.csv',index_col=0,parse_dates=True)
assert np.array_equal(q.index.values,d[np.flatnonzero(mon)-1].values) and len(q)==192
co=[];picks={};timing={};obs=[];gate=[];overlap=[]
def rank(x):return pd.Series(x).rank(pct=True).values
def rho(a,b):
    return np.corrcoef(a,b)[0,1] if np.std(a)*np.std(b)>0 else np.nan
for t in q.index:
    j=dates.get_loc(t);ids=m[m.date==t].col_id.to_numpy(int)
    w=px[j-252:j+1,ids];ids=ids[np.isfinite(w).all(0)];den=len(ids)
    vol=v[j-62:j+1,ids];u=src[j-62:j+1,ids]
    ok=np.isfinite(vol).all(0)&(u.min(0)==u.max(0))
    ids=ids[ok];vol=vol[:,ok]
    co.append(dict(date=t,price=den,volume=len(ids),rate=len(ids)/den))
    if len(ids)<.6*den:raise ValueError(co[-1])
    ret=np.diff(np.log(px[j-252:j+1,ids]),axis=0)
    rr=ret[-21:];vv=vol[-21:]
    surge=np.log(vv.mean(0)/vol[:42].mean(0))
    conf=(rr*vv).sum(0)/vv.sum(0)-rr.mean(0)
    z=pd.DataFrame(dict(mom=ret.sum(0),risk=ret.std(0),surge=surge,confirm=conf,diverge=-np.sign(rr.sum(0))*surge,reverse=-ret[-5:].sum(0),lowmax=-rr.max(0)),index=[names[i] for i in ids])
    z=z.rank(pct=True)
    for k in z:
        overlap.append(dict(date=t,signal=k,**z.corr()[k].to_dict()))
    for H in (5,21,63,252):
        if j+1+H>=len(dates):continue
        path=px[j+1:j+2+H,ids];good=np.isfinite(path).all(0)
        f=rank(path[-1,good]/path[0,good])
        a=z.loc[good];X=np.c_[np.ones(len(a)),a[['mom','risk']]]
        res=a.values-X@np.linalg.lstsq(X,a.values,rcond=None)[0]
        for l,k in enumerate(z):
            obs.append(dict(date=t,horizon=H,signal=k,n=len(a),missing=len(z)-len(a),ic=rho(a[k],f),partial=np.nan if l<2 else rho(res[:,l],f)))
    if t.month==12:
        a=px[j-504:j+1,ids];valid=np.isfinite(a).all(0);a=a[:,valid]
        assert a.shape[1]>=.6*den
        co[-1]['annual']=a.shape[1]
        train,test=np.split(np.diff(np.log(a),axis=0),2)
        x,y=np.split(np.diff(np.log(spy[j-504:j+1])),2);x=x-x.mean()
        e=test-y[:,None]*((x@train)/(x@x))
        b=z.loc[valid].rank(pct=True)
        b['res']=rank(e.sum(0)/e.std(0,ddof=1))
        b['dual']=.375*(b.mom+rank(test[-126:].sum(0)))+.25*b.res
        b['fusionV']=.75*b.mom+.25*b.confirm
        b['fusionL']=.75*b.mom+.25*b.lowmax
        assert np.isfinite(b.values).all()
        def top(k,n):return sorted(b.index,key=lambda i:(-b.at[i,k],i))[:n]
        picks[t.year+1]={k+('' if n==12 else str(n)):top(k,n) for k in ['mom','fusionV','fusionL','res','dual','confirm','lowmax'] for n in ([10,12,14] if k in ('mom','fusionV','fusionL') else [12])}
        timing[t.year+1]=bool(z.loc[picks[t.year+1]['mom'],'reverse'].mean()<.5)
    held=picks[d[j-s+1].year]['mom'];a=z.reindex(held).confirm.dropna()
    gate.append(dict(date=t,n=len(a),mean=a.mean(),weight=.5 if len(a)>=8 and a.mean()<.5 else 1.))
save('coverage',pd.DataFrame(co));save('ic',pd.DataFrame(obs));save('overlap',pd.DataFrame(overlap));save('gate',pd.DataFrame(gate))
(O/'picks.json').write_text(json.dumps(dict(picks=picks,delay=timing),indent=1))
print('signals',len(obs),min(r['rate'] for r in co),flush=True)
# SLX37: exposure snapshots only, no invented release dates.
status=json.loads((P/'external/status.json').read_text())
for k,r in status.items():
    if 'sha256' in r:assert hashlib.sha256((P/'external'/k).read_bytes()).hexdigest()==r['sha256']
cot=pd.read_csv(P/'external/TFF2024.zip',encoding='latin1',low_memory=False)
cot=cot[cot.iloc[:,0].str.startswith('S&P 500 Consolidated -')].copy()
assert cot.iloc[:,2].is_unique and (cot.Open_Interest_All>0).all()
for a in ['Asset_Mgr','Lev_Money']:
    cot[a]=(cot[a+'_Positions_Long_All']-cot[a+'_Positions_Short_All'])/cot.Open_Interest_All
save('cot_not_tradable',cot.iloc[:,[0,2,3,7,-2,-1]])
# Volatility curve and trend inputs freeze at previous close.
mat=q.ma200.to_numpy();inv=q.vix_inversion.to_numpy()
assert np.array_equal(mat,np.array([r['spy200'] for r in br]))
positive=np.array([spy[j]>spy[j-21] for j in np.flatnonzero(monthly)+s-1])
weak=np.array([r['breadth_vote']<1 for r in br])
def state(early):
    weight=1.;a=[]
    for i in range(len(q)):
        if mat[i] or (early and inv[i] and positive[i]):weight=1.
        elif weak[i]:weight=.5
        a.append(weight)
    return a
def daily(z):
    a=np.zeros(N);a[monthly]=z
    return np.maximum(0,pd.Series(a).replace(0,np.nan).ffill().fillna(0).values)
full=np.r_[0.,np.ones(N-1)]
risks=dict(ma=bread['spy200'],breadth=bread['breadth_vote'],hyst=daily(state(False)),panic=daily(state(True)),volume=daily([r['weight'] for r in gate]))
save('exposure',pd.DataFrame(dict(date=d,**risks,vote2=gf['vote2'])))
save('states',q.assign(positive21=positive,weak=weak,hyst=state(False),panic=state(True)).reset_index())
events=verified_events(dates,s,names)
def arm(k):
    if k=='SPY':return spy[s:,None],full[:,None],{}
    tick=sorted({t for a in picks.values() for t in a[k]})
    pos={a:b for b,a in enumerate(tick)}
    w=np.zeros((N,len(tick)))
    for yr,a in picks.items():
        w[np.ix_(d.year==yr,[pos[t] for t in a[k]])]=1/len(a[k])
    ve={}
    for i,t,r in events:
        if t in pos:ve.setdefault(i,[]).append((pos[t],r))
    return px[s:,[ix[t] for t in tick]],w,ve
arms={k:arm(k) for k in ['SPY',*picks[2010]]}
spec={k:(k,full,'cash') for k in arms}
for base in ('SPY','mom'):
    for k,z in risks.items():
        if k=='volume' and base=='SPY':continue
        spec[base+'_'+k]=(base,z,'cash')
        spec[base+'_const_'+k]=(base,full*z[1:].mean(),'cash')
    for mode in ('fixed','dynamic','both','bond'):
        spec[base+'_panic_'+mode]=(base,risks['panic'],mode)
    spec[base+'_fixed']=(base,full,'fixed')
# Ex-post attribution controls only. No new primary tests.
spec['mom_monthly']=('mom',full,'cash')
for base in ('mom','SPY'):
    spec[base+'_panic_corecash']=(base,.9*risks['panic'],'cash')
    spec[base+'_fixedcash']=(base,.9*full,'cash')
delay=full.copy()
for i in np.flatnonzero(annual):
    if timing[d[i].year]:delay[i:i+5]=0
spec['delay']=('mom',delay,'cash')
spec['6040']=('SPY',.6*full,'bond')
spec['static4']=('SPY',.6*full,'four')
# Annual reset stock selection; dynamic legs monthly reset all sides.
scens=[('primary',10,1.),('cost30',30,1.),('zero',10,0.)]
nav={};stats=[]
for sc,bp,recovery in scens:
    for key,(b,z,mode) in spec.items():
        prices,w,ve=arms[b];reserve=gl[s:];frac=np.zeros(N);floor=0
        wt=w*z[:,None]
        force=annual if key in arms or key=='delay' else monthly
        if mode in ('fixed','both'):wt=.9*wt;floor=.1
        if mode in ('dynamic','both'):frac=gf['vote2']
        if mode=='bond':reserve=ief;frac=full
        if mode=='four':
            prices=np.column_stack((prices,ief));wt=np.column_stack((wt,.2*full));floor=.1
        value,st,gw,de=allocate_verified(prices,reserve,wt,frac,force,monthly,bp,recovery,cash,floor=floor,verified=ve)
        stats.append(dict(key=key,sc=sc,target=z[1:].mean()*(.9 if mode in ('fixed','both') else 1),reserve=mode,**st))
        nav[key,sc]=value
    for k in ['confirm','lowmax','res']:
        nav['ind_'+k,sc],fee=combine(nav['mom',sc],nav[k,sc],annual,bp)
        stats.append(dict(key='ind_'+k,sc=sc,transfer_fee=fee))
    for name,a,b in [('balanced','SPY_panic','mom_panic'),('balanced_plain','SPY','mom'),('balanced_gold','SPY_panic_both','mom_panic_both')]:
        x=y=5000.;series=[x+y];fees=0
        for i in range(1,N):
            x*=nav[a,sc][i]/nav[a,sc][i-1];y*=nav[b,sc][i]/nav[b,sc][i-1]
            if annual[i]:
                fee=abs(x-y)*bp/10000;fees+=fee;x=y=(x+y-fee)/2
            series.append(x+y)
        nav[name,sc]=np.array(series);stats.append(dict(key=name,sc=sc,transfer_fee=fees))
    print(sc,'done',flush=True)
save('accounting',pd.DataFrame(stats))
def old(path):
    x=pd.read_csv(path+'/nav.csv.gz',index_col=0,parse_dates=True)
    assert np.array_equal(x.index.values,d.values)
    return x
risk=old('lab34/results')
for sc,bp,_ in scens:
    for a,b in [('SPY','SPY'),('SPY_ma','MA200'),('SPY_breadth','breadth_vote')]:
        np.testing.assert_allclose(nav[a,sc],risk[b+'__'+str(bp)].values,rtol=1e-10)
    for k in ['vrp_negative','vix_inversion','rv20']:
        nav[k,sc]=risk[k+'__'+str(bp)].values
for path,keys,prefix in [('lab24/results/path_12',['R35','raw','dual_res','dr_skipmonth'],'old_'),('lab19/results',['margin_broad','margin_mom_broad','profit_broad','profit_mom_broad'],'old_'),('lab29/results',['raw_matched','quality'],'29_'),('lab31/results',['raw_matched','low_growth'],'31_')]:
    zz=old(path)
    for k in keys:
        for sc,_,_ in scens:nav[prefix+k,sc]=zz[k+'__'+('unresolved_zero' if sc=='zero' else sc)].values
frame=pd.DataFrame({k+'__'+sc:x for (k,sc),x in nav.items()},index=d)
assert (frame>0).all().all()
frame.to_csv(O/'nav.csv.gz',index_label='date',compression=dict(method='gzip',mtime=0))
# Audit prior identities and gaps without selecting on subsequent availability.
panel=pd.read_csv('lab31/results/panel.csv.gz',dtype={'cik':str})
look=panel.set_index(['year','ticker'])
audit=[]
for y,models in picks.items():
    for k,ss in models.items():
        for t in ss:
            row=look.loc[(y-1,t)]
            active=np.flatnonzero(d.year==y)
            # also include next January execution day if available
            a=active[0];b=min(N,active[-1]+2)
            miss=np.flatnonzero(~np.isfinite(px[s+a:s+b,ix[t]]))
            g=a+miss[0] if len(miss) else None
            audit.append(dict(year=y,arm=k,ticker=t,cik=row.cik,prior=row.prior,unique=row.unique,sic=row.sic,
                first_missing=str(d[g].date()) if g is not None else '',known_cash=any(i==g and t==stock for i,stock,_ in events)))
save('identity_gaps',pd.DataFrame(audit))
