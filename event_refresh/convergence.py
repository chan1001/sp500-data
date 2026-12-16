from vol_study import *
from selective import special
import vol_drift as dv
# id, ranking, vol, drift, refresh priority on reentry, early reentry, comparison parent
plans=[
 ('base','base','21_45',0,0,0,'base'),('N','N','21_45',0,0,0,'base'),('V','base','21_40',0,0,0,'base'),
 ('NV','N','21_40',0,0,0,'N'),('N42','N','42_40',0,0,0,'NV'),('BV','B','21_40',0,0,0,'NV'),('DV','D','21_40',0,0,0,'NV'),
 ('NVd','N','21_40',1,0,0,'NV'),('NVr','N','21_40',0,1,0,'NV'),('NVe','N','21_40',0,0,1,'NV'),
 ('NVre','N','21_40',0,1,1,'NV'),('NVdre','N','21_40',1,1,1,'NV'),
 ('Nr','N','21_45',0,1,0,'N'),('Ne','N','21_45',0,0,1,'N')]
def setup(plan,m):
 name,tag,rule,drift,refresh,early,_=plan
 dv.flags=special('R60_3' if early else 'hold')
 dv.limit=.05 if drift else 1.
 dates=ends[d.month[ends]==m]
 @functools.lru_cache(None)
 def fn(i):
  a=dates[np.searchsorted(dates,i,side='right')-1]
  if a==i or not refresh:return choose(tag,a)
  old=ordered(a,ranks(a)[0],'M_6_1')
  return baskets(ordered(i,old,'M_6_1'))
 @functools.lru_cache(None)
 def ov(i,sel,mode):
  w=fn(sel)[mode];ids=[k for k in w if np.isfinite(p[i-149:i+1,k]).all()]
  if not ids:return {}
  h=p[i-149:i+1,ids];x=(h[1:]/h[:-1]-1)@(np.array([w[k] for k in ids])/6)
  n,t=map(int,rule.split('_'))
  f=.5 if np.std(x[-n:],ddof=1)*np.sqrt(252)>t/100 else 1
  return {k:f*w[k]/6*(.5 if h[-1,j]<h[:,j].mean() else 1) for j,k in enumerate(ids)}
 dv.pick=fn;dv.overlay=ov
 return functools.partial(dv.drift,refresh,m)
def trial(plan):
 name=plan[0];rows=[];years={}
 for m in range(12,0,-1):
  run=setup(plan,m)
  v,t,tr,ev,miss,unk=run()
  if m==12:
   check={'base':23.05,'N':24.65,'V':24.05,'NV':25.66,'N42':25.53,'BV':25.29,'DV':25.40,'NVd':26.10,'Nr':25.46,'Ne':25.07}
   if name in check:assert met(v)[0]==check[name],(name,met(v))
   if name in ['base','N']:assert abs(v-np.load('paths.npz')[('base' if name=='base' else 'N')+'M3']).max()<1e-9
  a=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
  years[name+str(m)]=a
  ex=100*((1+a[~a.index.year.isin([2007,2021])]).prod()**(1/18)-1)
  high=met(run(fee=.003)[0]);cash=met(run(gold=False)[0]) if m==12 else [np.nan]*2
  row=[name,m,*stats(v),ex,t/20,tr,*high[:2],*cash[:2],' '.join(sorted(miss)),' '.join(sorted(unk))]
  rows.append(row)
 print(name,np.round(rows[0][2:10],2),flush=True)
 return rows,years
if __name__=='__main__':
 with Pool(6) as w:res=w.map(trial,plans,chunksize=1)
 z=pd.DataFrame(sum([a for a,b in res],[]),columns='model anchor CAGR MDD early late ex2 worst worst5 ex0721 turn resets fee30 feeDD noGold cashDD missing sector'.split())
 z.round(6).to_csv('convergence.csv',index=False)
 pd.DataFrame({k:v for a,b in res for k,v in b.items()}).to_csv('convergence_years.csv')
