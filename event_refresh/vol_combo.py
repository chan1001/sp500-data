from vol_study import *
from internal import calc,signals,mask
import basket_response as br
def job2(spec):
 tag,m=spec
 x=calc(tag,m);sig=signals(x)
 rows=[]
 for rule in ['21_45','21_40','42_40']:
  install(tag,rule);br.overlay=q.overlay;br.pick=q.pick
  for cut in [0,.25,.5]:
   active=mask(x['on'],sig['joint'],10)
   br.scale=np.where(active,1-cut,1.)
   v,t,*_=br.sim_guard(0,m)
   if cut==0:assert np.max(abs(v-compare(0,m)[0]))<1e-9
   a=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
   ex=(1+a[~a.index.year.isin([2007,2021])]).prod()**(1/18)-1
   k=np.argmin(v/np.maximum.accumulate(v))
   row=[tag,m,rule,cut,*stats(v),ex*100,t/20,d[start+k].date()]
   if m==12:row.append(met(br.sim_guard(0,m,fee=.003)[0])[0])
   else:row.append(np.nan)
   rows.append(row)
 return rows
if __name__=='__main__':
 with Pool(6) as w:r=w.map(job2,[(tag,m) for m in range(12,0,-1) for tag in ['N','base']])
 z=pd.DataFrame(sum(r,[]),columns='tag anchor rule cut CAGR MDD early late ex2 worst worst5 ex0721 turn trough cost30'.split())
 z.round(4).to_csv('vol_combo.csv',index=False);print(z[z.anchor==12].round(2).to_string(index=False))
