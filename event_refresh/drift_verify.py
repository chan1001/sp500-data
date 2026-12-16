import vol_drift as dv
from vol_study import *
def trial(spec):
 tag,m=spec;rows=[]
 for rule in ['21_45','21_40']:
  install(tag,rule);dv.overlay=q.overlay;dv.pick=q.pick
  for lim in [1,.025,.05,.075]:
   dv.limit=lim
   v,t,tr,*_=dv.drift(0,m)
   y=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
   high=dv.drift(0,m,fee=.003)[0]
   ex=100*((1+y[~y.index.year.isin([2007,2021])]).prod()**(1/18)-1)
   low=np.argmin(v/np.maximum.accumulate(v))
   row=[tag,m,rule,lim,*stats(v),ex,t/20,tr,d[start+low].date(),*met(high)[:2]]
   if m==12:
    cashv=dv.drift(0,m,gold=False)[0]
    row+=list(met(cashv)[:2])
   else:row+=[np.nan,np.nan]
   rows.append(row)
 return rows
if __name__=='__main__':
 with Pool(6) as w:r=w.map(trial,[(tag,m) for m in range(12,0,-1) for tag in ['N','base','B','D']])
 z=pd.DataFrame(sum(r,[]),columns='tag anchor rule limit CAGR MDD early late ex2 worst worst5 ex0721 turn resets trough fee30 DD30 cash DDcash'.split())
 z.round(5).to_csv('drift_verify.csv',index=False)
 print(z[(z.anchor==12)&(z.rule=='21_40')].round(2).to_string(index=False))
