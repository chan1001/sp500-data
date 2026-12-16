from independent27 import *
import inspect
from multiprocessing import get_context
exec(open('shelter.py').read().split('import inspect')[1].split('exec(source)')[0])
source=source.replace('pause=False','pause=0').replace('if pause:\n     if close and above:','''weak=(h[-1]<h[-50:].mean(0)).sum()>=4
    if pause:
     if pause==1 and dd>=.15:pause=2
     elif (close or rule in ['fast','stepsfast']) and above:''').replace('pause=True','pause=2')
source=source[:source.index('    elif hold and')] + '''    elif hold:
     if dd>=threshold and (rule!='breadth' or weak):pause=2
     elif rule.startswith('steps') and dd>=.10:pause=1
  if pause==1:target={k:v*.5 for k,v in target.items()}
  if pause==2:target={}
  '''+source[source.index('if prior_pause!=pause:'):]
source=source.replace(' if on else {}',' if on and pause!=2 else {}').replace('elif (close or','elif (close or')
# retain targets for immediate resume
source=source.replace(' if on and pause!=2 else {}',' if on else {}')
source=source.replace("rule!='none'","rule not in ('none','base')")
exec(source)
def run(job):
 global rule,threshold,fee,policy
 rule,threshold,fee=job;policy='cash'
 v,(ev,log)=shield('base' if rule=='base' else 'NVRED',D,A,G,False,merger={'WBD':31.01666668/30.95})
 w=v.loc[:'2025'];y=w.groupby(w.index.year).last().pct_change().dropna()*100
 dd=lambda u:100*(u/u.cummax()-1).min()
 r=w.pct_change().dropna()
 row=[rule,threshold,fee,100*(w.iloc[-1]**.05-1),dd(w),100*r.std()*252**.5,y.min(),y.idxmin(),y.nsmallest(5).mean(),sum(t[7] for t in ev if t[2].year<2026),sum(p==2 and D[i].year<2026 for i,p in log),w.iloc[-1]]
 if D[-1].year==2026:
  l=v.loc['2025-12-31':];row.extend([100*(l.iloc[-1]/l.iloc[0]-1),dd(l)])
 return row,y
if __name__=='__main__':
 import sys
 D,A,G=dates,P,z['g']
 if len(sys.argv)>1:
  from bridge26 import panel
  D,A,G=panel()
 jobs=[(s,t,f) for f in [.001,.003] for s,t in [('base',.15),('none',.15),('stop',.14),('stop',.15),('stop',.16),('fast',.15),('steps',.15),('stepsfast',.15),('breadth',.15)]]
 with get_context('fork').Pool(4) as pool:out=pool.map(run,jobs,chunksize=1)
 q=pd.DataFrame([r for r,y in out],columns='rule threshold fee cagr dd vol worst year worst5 resets stops multiple'.split()+(['ytd','dd26'] if len(sys.argv)>1 else []))
 print(q.round(3).to_string(index=False));q.to_csv('rescue.csv',index=False)
 a=pd.concat([y.rename(s+str(t)) for (s,t,f),(r,y) in zip(jobs,out) if f==.001],axis=1)
 a.to_csv('rescue_year.csv');print(a.round(1))
