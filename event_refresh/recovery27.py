from regime27 import *
from itertools import combinations
keys=['full','half','long','leaders','high','ma50','ma200','joint','gold']
exec(dv.src.replace('  full=ann','''  if i==first:until=-1
  if enter and i in chosen:until=next(j for j in range(i+1,end+1) if month[j])
  if i<until:tgt={k:z*.5 for k,z in tgt.items()}
  full=ann'''),dv.__dict__)
def observe(i,m):
 a=ends[(ends<=i)&(d[ends].month==m)][-1];ks=ranks(a)[0][:6]
 def breadth(n):
  x=p[i-n+1:i+1,u[i]];ok=np.isfinite(x).all(0)
  return np.mean(x[-1,ok]>x[:,ok].mean(0)),ok.sum()
 b,f=breadth(50);c,l=breadth(200)
 h=p[i-251:i+1,ks];ok=np.isfinite(h[-64:]).all(0);valid=np.isfinite(h).all(0)
 rel=s[i]/s[i-63];gd=g[i]/g[i-63]
 leader=np.mean(h[-1,ok]/h[-64,ok]>rel)
 high=np.mean(h[-1,valid]/h[:,valid].max(0)>=s[i]/max(s[i-251:i+1]))
 return [leader,ok.sum(),high,valid.sum(),b,f,c,l,100*(gd-rel)], [False,True,waits[i]>=60,leader<.5,high<.5,b<.5,c<.5,leader<.5 and c<.5,gd>rel]
def worker(m):
 obs=[observe(i,m) for i in entries]
 run=setup(('', 'N','21_40',0,1,0,''),m)
 rows=[];ev=[]
 for j,k in enumerate(keys):
  dv.chosen={i for i,(_,v) in zip(entries,obs) if v[j]}
  x,t,n,*_=run();cash0=run(gold=False)[0];hi=run(fee=.003)[0]
  if j==0:base=x;bc=cash0
  if j==1:
   changes=[]
   for i,(features,_) in zip(entries,obs):
    last=min([t for t in off if t>i]+[end-1]);b=min(last,ends[ends.searchsorted(i)+1])
    def relative(v,ref):return np.log((v[last+1-start]/v[i-start])/(ref[last+1-start]/ref[i-start]))
    changes.append(relative(x,base))
    ev.append([m,d[i].date(),waits[i],last-i,*features,100*(base[b+1-start]/base[i-start]-1),100*np.expm1(changes[-1]),100*np.expm1(relative(cash0,bc))])
  ix=[t for t,i in enumerate(entries) if i in dv.chosen]
  win=rank=ex=0
  if j:
   val=sum(changes[t] for t in ix)
   assert abs(np.log(x[-1]/base[-1])-val)<1e-7
   win=sum(changes[t]>1e-9 for t in ix)
   rank=np.mean([sum(changes[t] for t in h)>=val-1e-10 for h in combinations(range(14),len(ix))])
   ex=100*base[-1]**.05*np.expm1((val-max([changes[t] for t in ix]+[0]))/20)
  rows.append([m,k,len(ix),win,*met(x),*episodes(x),met(hi)[0],met(cash0)[0],rank,ex])
 return rows,ev
if __name__=='__main__':
 with Pool(5) as pool:out=pool.map(worker,range(1,13))
 z=pd.DataFrame(sum([r for r,e in out],[]),columns='m rule count wins ann dd early late deep split high cash randomTail ex1'.split())
 e=pd.DataFrame(sum([e for r,e in out],[]),columns='m signal wait days leaders n63 high n252 ma50 n50 ma200 n200 goldSpread first advantage cashAdv'.split())
 assert z.query('m==12').ann.iloc[:3].tolist()==[26.43,26.38,26.82]
 z.to_csv('recovery27.csv',index=False);e.to_csv('recovery27_events.csv',index=False)
 print(z.tail(9).round(3).to_string(index=False));print(e.tail(14).round(3).to_string(index=False))
 for k in keys:
  h=z[z.rule==k].set_index('m').drop(columns='rule')-z[z.rule=='full'].set_index('m').drop(columns='rule')
  print(k,h.ann.mean().round(3),sum(h.ann>0),sum(h.high>0),h.dd.mean().round(3),h.cash.mean().round(3))
