from bridge26 import *
from multiprocessing import get_context
import inspect
source=inspect.getsource(simulate).replace('def simulate','def shield').replace('staged=False\n for t','staged=False;pause=False;peak=None;log=[];weakDays=0;active=0\n for t')
source=source.replace('  drift=name', '''  prior_pause=pause
  if not on:
   pause=False;peak=None;weakDays=0
  else:
   if peak is None:peak=nav[-1]
   peak=max(peak,nav[-1])
   dd=1-nav[-1]/peak
   if rule!='none':
    h=A[t-99:t+1,current[:6]]
    h=h[:,np.isfinite(h).all(0)]
    above=h.shape[1]>=3 and (h[-1]/h[0]).mean()>=(h/h[0]).mean()
    weakDays=0 if above else weakDays+1
    if pause:
     if close and above:pause=False;peak=nav[-1]
    elif hold and ((rule=='ma' and not above) or (rule=='both' and not above and dd>=.10) or (rule=='d10' and dd>=.10) or (rule=='d15' and dd>=.15)):
     pause=True
  if pause:target={}
  if prior_pause!=pause:log.append((t,pause))
  drift=name''').replace('full=annual or prev!=target or drift','full=annual or prev!=target or drift or prior_pause!=pause').replace('    net=value-.001','    if (pause and policy=="cash") or (policy=="trend" and G[t]<G[t-199:t+1].mean()):metal=0\n    net=value-fee').replace('D[start:]),events','D[start:]),(events,log)')
exec(source)
cases=[('none','orig'),('none','trend')]+[(k,h) for k in ['d10','d15','ma','both'] for h in ['orig','cash','trend']]
def trial(job):
 global policy,rule,fee
 rule,policy,fee=job
 x,(events,log)=shield('NVRED',D,A,G,False,merger={'WBD':31.01666668/30.95})
 return job,x,events,log
def stats(v):
 return round(100*(v.iloc[-1]/v.iloc[0]-1),3),round(100*(v/v.cummax()-1).min(),3)
if __name__=='__main__':
 D,A,G=panel()
 with get_context('fork').Pool(5) as pool:out=pool.map(trial,[(k,h,f) for f in [.001,.003] for k,h in cases],chunksize=1)
 rows=[];detail=[]
 for (k,h,f),v,ev,log in out:
  if k=='none' and h=='orig':base=v
  w=v.loc[:'2025-12-31'];l=v.loc['2025-12-31':];saved=[]
  for j,(i,pause) in enumerate(log):
   if not pause:continue
   t=log[j+1][0]+1 if j+1<len(log) else len(D)-1
   a=D[i];b=D[t];adv=100*(v[b]/v[a]-base[b]/base[a])
   if b.year<=2025:saved.append(adv)
   if f==.001:detail.append([k,h,a.date(),D[i+1].date(),b.date(),t-i-1,100*(base[b]/base[a]-1),adv])
  ann=lambda x,n:round(100*((x.iloc[-1]/x.iloc[0])**(1/n)-1),3)
  rows.append([k,h,f,ann(w,20),stats(w)[1],ann(w.loc[:'2015'],10),ann(w.loc['2015-12-31':],10),len(saved),sum(s>0 for s in saved),sum(s<0 for s in saved),sum(t[7] for t in ev if t[2].year<2026),*stats(l)])
 q=pd.DataFrame(rows,columns='rule policy fee ann dd early late exits saved missed resets ytd dd26'.split())
 q.to_csv('shelter.csv',index=False)
 pd.DataFrame(detail,columns='rule policy signal fill until sessions original advantage'.split()).to_csv('shelter_events.csv',index=False)
 print(q.head(len(cases)).to_string(index=False))
