"""SLX51/54/55. All seen. No imputation or publication timing optimization."""
import sys,json,itertools
from pathlib import Path
import duckdb,numpy as np,pandas as pd
from pqm_signal_lab_slx03c2 import replay,cash_series
from pqm_signal_lab_slx07 import daily_flags
from pqm_signal_lab_sl04a import digest,EXPECTED
from test_family import holm
O=Path('lab55/results')
def save(x,name):x.to_csv(O/(name+'.csv'),float_format='%.11g')
file=Path(sys.argv[1])/'input/data/prices.parquet'
assert digest(file)==EXPECTED['prices']
db=duckdb.connect()
db.read_parquet(str(file)).create_view('p')
etf=db.sql("select date,ticker,adj_close from p where ticker in ('SPY','GLD','IEF') and date between '2005-01-01' and '2025-12-31'").df().pivot(index='date',columns='ticker',values='adj_close').dropna(subset=['SPY']).sort_index()
assert etf.gt(0).all().all()
dates=etf.index;cash=cash_series(dates,O)[0]
qs=pd.read_csv(O/'quarters.csv',index_col=0)
last=etf.groupby(dates.to_period('Q')).apply(lambda z:z.index[-1])
eligible={}
for t,day in last.items():
    if str(t) not in qs.index:continue
    r=qs.loc[str(t)]
    if r.status=='paired' and pd.Timestamp(r.bound)<day:
        eligible[t+1]=r
years=[y for y in range(2010,2026) if all(pd.Period(f'{y}Q{k}') in eligible for k in range(1,5))]
print('admissible years',years)
groups=[list(g) for i,g in itertools.groupby(years,key=lambda y:y-years.index(y))]
primary=set(range(2010,2025)).issubset(years)
use=list(range(2010,2025)) if primary else max(groups,key=len)
assert len(use)>=8
L,H=use[0],use[-1]
start=dates.get_loc(last[pd.Period(f'{L-1}Q4')]);stop=dates.get_loc(last[pd.Period(f'{H}Q4')])+1
d=dates[start:stop];q=d.to_period('Q');force=np.r_[False,q[1:]!=q[:-1]]
vote=daily_flags(etf.GLD.values,dates,start)[0]['vote2'][:len(d)]
dec=[]
for i in np.flatnonzero(force):
    r=eligible[q[i]];prior=eligible.get(q[i]-1)
    dec.append(dict(quarter=str(q[i]),signal=str(q[i]-1),bound=r.bound,formation=str(d[i-1].date()),execution=str(d[i].date()),tight=r.tight,demand=r.demand,credit=int(r.tight>0),joint=int(r.tight>0 and r.demand<0),vote=vote[i],stale=int(prior.tight>0) if prior is not None else np.nan))
a=pd.DataFrame(dec);assert len(a)==4*len(use)
assert (a.bound<a.formation).all() and (a.formation<a.execution).all()
save(a,'decisions')
pos=a.credit.mean()
arms={'cash':0,'gold':1,'bond':0,'half':.5,'matched':pos,'credit':a.credit,'joint':a.joint,'vote':a.vote}
if a.stale.notna().all():arms['stale']=a.stale
arms['annual_Q4']=np.repeat(a.credit.values[::4],4)  # descriptive frequency bridge
curves={};stats=[]
for k,weight in arms.items():
    g=np.broadcast_to(np.array(weight),(len(a),))
    assert np.isfinite(g).all()
    w=np.zeros((len(d),3));w[1:,0]=.60;w[1:,1]=.4 if k=='bond' else .3
    w[1:,2]=.10*g[force.cumsum()[1:]-1]
    for bp in (10,30):
        v,st=replay(etf[['SPY','IEF','GLD']].values[start:stop],w,force,bp,1.,cash[start:stop])
        assert st['missing_events']==st['rejected']==0
        daily=np.diff(np.log(v))
        stats.append(dict(arm=k,bp=bp,avg_gold=.10*g.mean(),cagr=(v[-1]/v[0])**(252/len(daily))-1,mdd=min(v/np.maximum.accumulate(v)-1),vol=np.expm1(daily).std(ddof=1)*np.sqrt(252),**st))
        curves[k+str(bp)]=v
save(pd.DataFrame(stats),'metrics')
nav=pd.DataFrame(curves,index=d)
nav.to_csv(O/'nav.csv.gz',compression=dict(method='gzip',mtime=0))
Y=np.log(nav).diff().iloc[1:].groupby(d[1:].year).sum()
save(Y,'annual_log')
# Attribution linked to realized close-to-close holding intervals; first trade included.
ix=np.flatnonzero(force);right=np.r_[ix[1:]-1,len(d)-1]
edge=pd.DataFrame(np.log(nav.values[right]/nav.values[ix-1]),columns=nav.columns,index=a.quarter)
np.testing.assert_allclose(Y.sum(),edge.sum(),atol=1e-10)
save(edge,'quarter_log')
runs=(a.credit!=a.credit.shift()).cumsum().values
def pvalue(v):
    b=np.add.reduceat(v,np.arange(0,len(v),2))
    signs=np.array(list(itertools.product([-1,1],repeat=len(b))))
    return np.mean(signs@b>=sum(b)-1e-12)
comparisons=[]
for k,b in [('credit','matched'),('credit','gold'),('credit','vote'),('joint','credit'),('credit','cash'),('credit','bond'),('credit','half'),('credit','annual_Q4'),('annual_Q4','gold')]+([('stale','matched')] if 'stale' in arms else []):
    v=Y[k+'10']-Y[b+'10'];e=edge[k+'10']-edge[b+'10']
    totals=e.groupby(runs).sum();counts=e.groupby(runs).size();best=totals[a.credit.groupby(runs).first()==1].idxmax()
    comparisons.append(dict(arm=k,base=b,annual_mean=v.mean(),cost30=(Y[k+'30']-Y[b+'30']).mean(),wins=sum(v>1e-12),early=v.iloc[:len(v)//2].mean(),late=v.iloc[len(v)//2:].mean(),drop2=v.nsmallest(len(v)-2).mean(),drop_run=4*(e.sum()-totals[best])/(len(e)-counts[best]),rolling5_min=v.rolling(5).mean().min(),rolling5_pos=sum(v.rolling(5).mean()>1e-12),p=pvalue(v.values) if len(comparisons)<4 else None))
z=pd.DataFrame(comparisons);z.loc[:3,'holm']=holm(z.p[:4]);save(z,'pairs')
print(z.to_string(index=False))
# Calendar-quarter interactions, all decisions known before start of quarter.
old=pd.read_csv('lab42/results/nav.csv.gz',index_col=0,parse_dates=True).loc[d[0]:d[-1]]
assert np.array_equal(d.values,old.index.values)
active={r['year']+1 for r in json.load(open('lab19/results/result.json'))['coverage'] if r['margin_broad']['active']}
res=[]
for sc in ('primary','cost30','zero'):
    for k,b in [('mom','SPY'),('old_R35','SPY'),('old_margin_broad','old_margin_mom_broad')]:
        f=np.log(old[k+'__'+sc]/old[b+'__'+sc]).diff().iloc[1:].groupby(q[1:]).sum()
        g=a.copy();g['log_edge']=f.values
        if k.startswith('old_margin'):g=g[g.quarter.str[:4].astype(int).isin(active)]
        for key in ('credit','joint'):
            agg=g.groupby(key).log_edge
            res.append(dict(arm=k,base=b,scenario=sc,signal=key,n1=sum(g[key]==1),n0=sum(g[key]==0),yes=agg.mean().get(1),no=agg.mean().get(0),corr=g.tight.corr(g.log_edge),years=g.quarter.str[:4].nunique()))
save(pd.DataFrame(res),'interactions')
print('primary',primary,'tight',sum(a.credit),'episodes',sum(a.credit.groupby(runs).first()),'joint',sum(a.joint))
# Ancillary diagnostics only, no new threshold or family.
panel=a.set_index('quarter').join(edge)
panel['run']=runs
panel['gold_m_cash']=panel.gold10-panel.cash10
panel['gold_m_bond']=panel.gold10-panel.bond10
panel['credit_m_matched']=panel.credit10-panel.matched10
panel['credit_m_gold']=panel.credit10-panel.gold10
panel['joint_m_credit']=panel.joint10-panel.credit10
panel['spread']=qs.loc[a.signal,'spread'].values
save(panel,'attribution')
save(panel.groupby('run').agg(start=('signal','first'),end=('signal','last'),credit=('credit','first'),n=('credit','size'),vs_matched=('credit_m_matched','sum'),vs_gold=('credit_m_gold','sum')),'runs')
print(panel.groupby('credit')[['gold_m_cash','gold_m_bond','credit_m_matched','vote']].mean())
print('spread overlap',panel.spread.count(),panel.tight.corr(panel.spread))
source=pd.read_csv(O/'quarters.csv',index_col=0)
print('pdf availability',source.loc[a.signal].pdf_release.notna().sum())
for col in ['credit_m_matched','credit_m_gold','joint_m_credit']:
    print(col,4*panel.loc[panel.signal!='2018Q2',col].mean())
