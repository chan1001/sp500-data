from rescue import *
if __name__=="__main__":
 from bridge26 import panel
 D,A,G=panel()
src=source.replace('  prior_pause','  prior_pause').replace('t-99:t+1','t-window+1:t+1').replace('dd>=.15','dd>=threshold').replace('dd>=.10','dd>=low').replace("]) and above:","]) and above:").replace("']) and above:", "']) and above:").replace("and above:pause","and above and streak>=confirm:pause").replace('    weak=','    streak=streak+1 if above else 0\n    weak=').replace('weakDays=0','streak=0;weakDays=0',2)
src=src.replace('  if full or close:',"""  prev=target
  queue.append((full,close,target,pause,t))
  if len(queue)>lag:
   full,close,target,mode,i=queue.pop(0)
  else:full=close=False
  if full or close:
   tape[t+1]=(full,target,mode,i)""").replace('Y[t-2]<Y[t-65]','Y[i-2]<Y[i-65]').replace('pause and policy','mode and policy').replace('prev=target;nav','nav')
src=src.replace("   tape[t+1]","   target={k:v for k,v in target.items() if np.isfinite(A[t+1,k])}\n   tape[t+1]")
exec(src)
def test(j):
 global rule,low,threshold,window,confirm,lag,fee,policy,queue,tape
 rule,low,threshold,window,confirm,lag,fee=j;policy='cash';queue=[];tape={}
 v,(ev,log)=shield('NVRED',D,A,G,False,merger={'WBD':31.01666668/30.95})
 w=v.loc[:'2025'];l=v.loc['2025-12-31':]
 dd=lambda x:100*(x/x.cummax()-1).min()
 if j in standard:
  C=rate('cash.csv',D);Y=rate('rates.csv',D);cash=1;units={};g=0;orders=0
  for b in range(D.get_loc(v.index[0])+1,len(D)):
   cash*=1+C[b-1]*(D[b]-D[b-1]).days/36000
   for k in list(units):
    if not np.isfinite(A[b,k]):
     cash+=units.pop(k)*A[b-1,k]*(31.01666668/30.95 if ticks[k]=='WBD' else 1)
   old={k:u*A[b,k] for k,u in units.items()};value=cash+g*G[b]+sum(old.values())
   if b in tape:
    full,tr,m,i=tape[b];assert b==i+1
    rateG=0 if m else (.8 if Y[i-2]<Y[i-65] else .5)
    left,right=0,value
    for _ in range(50):
     n=(left+right)/2;new={k:n*p for k,p in tr.items()} if full else old
     metal=(n-sum(new.values()))*rateG
     trades=[abs(metal-g*G[b])]+[abs(new.get(k,0)-old.get(k,0)) for k in new.keys()|old.keys()]
     if n+fee*sum(trades)>value:right=n
     else:left=n
    orders+=sum(t>1e-9 for t in trades) if D[b].year<2026 else 0
    if not all(np.isfinite(A[b,k]) for k in new):print(D[b],[(ticks[k],x) for k,x in new.items() if not np.isfinite(A[b,k])])
    units={k:x/A[b,k] for k,x in new.items()};g=metal/G[b];cash=n-metal-sum(new.values());value=n
   assert abs(value/v[D[b]]-1)<1e-9
  print(rule,orders,[(str(D[i].date()),p) for i,p in log if D[i].year==2026],flush=True)
 return [*j,100*(w.iloc[-1]**.05-1),dd(w),100*(l.iloc[-1]/l.iloc[0]-1),dd(l),dd(v)]
standard=[(r,.1,.15,100,1,0,.001) for r in ['none','stop','stepsfast']]
jobs=standard+[(*j[:5],1,.001) for j in standard]+[(*j[:6],.003) for j in standard]+[('stepsfast',a,b,100,1,0,.001) for a in [.09,.1,.11] for b in [.14,.15,.16] if (a,b)!=(.1,.15)]+[('stepsfast',.1,.15,w,c,0,.001) for w in [20,50,100] for c in [1,3] if (w,c)!=(100,1)]
if __name__=='__main__':
 with get_context('fork').Pool(5) as p:q=pd.DataFrame(p.map(test,jobs,chunksize=1),columns='rule low high ma days delay fee ann dd ytd dd26 allDD'.split())
 q.to_csv('converge.csv',index=False);print(q.round(2))
