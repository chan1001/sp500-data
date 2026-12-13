import csv,gzip,json,statistics,math,os
paths=['lab83/results/benchmark_nav.csv.gz','lab19/results/nav.csv.gz','lab128/results.json','lab122/results.json']
if not os.path.exists(paths[0]):paths=['p'+str(i) for i in range(4)]
C,S=[list(csv.DictReader(gzip.open(p,'rt'))) for p in paths[:2]]
d=[r['date'] for r in C];assert d==sorted(set(d))==[r['date'] for r in S] and len(d)==4025
j=d.index('2020-12-31')
def path(rows,k):
 a=[float(r[k+'__'+sc]) for r in rows];assert min(a)>0;return a
def metric(a,dates=None):
 if dates is None:dates=d[-len(a):]
 p=0;events=[];loss=ml=0;dd=[]
 for i,x in enumerate(a):
  if x>=a[p]:
   if i>p+1:events.append((p,t,i))
   p=t=i
  elif x<a[t]:t=i
  dd.append(100*(x/a[p]-1))
  loss=loss+1 if i and x<a[i-1] else 0;ml=max(ml,loss)
 if p<len(a)-1:events.append((p,t,None))
 def info(e):
  p,t,r=e
  return [dates[p],dates[t],dates[r] if r else None,dd[t],(r or len(a)-1)-p,r-t if r else None]
 return dict(g=100*((a[-1]/a[0])**(252/(len(a)-1))-1),deep=info(min(events,key=lambda e:dd[e[1]])),longest=info(max(events,key=lambda e:(e[2] or len(a)-1)-e[0])),under10=sum(x<=-10 for x in dd),under15=sum(x<=-15 for x in dd),loss=ml,ulcer=math.sqrt(statistics.mean(x*x for x in dd)),worst={n:min(100*(x/y-1) for x,y in zip(a[n:],a)) for n in [1,21,63,252] if n<len(a)})
def mix(lag):
 u,v=.8,.2;nav=[1];fee=0
 for i in range(j+1,len(d)):
  u*=a[i]/a[i-1];v*=b[i]/b[i-1]
  if i-lag>j and d[i-lag][:4]!=d[i-lag-1][:4]:
   value=u+v;cost=2*abs(v-.2*value)*bp;fee+=cost/value;u,v=.8*(value-cost),.2*(value-cost)
  nav.append(u+v)
 return nav
out={}
for sc in ['primary','cost30','unresolved_zero']:
 bp=.003 if sc=='cost30' else .001
 a=path(C,'RSI70_candidate_missing_defer__dynamic_vote');b=path(S,'margin_prior365');spy=path(C,'SPY')
 signals={i:.2 if spy[i]<statistics.mean(spy[i-199:i+1]) else 0 for i in range(j,len(d)-1) if d[i][:7]!=d[i+1][:7]}
 def sim(name,lag=1,fixed=None):
  u,v=1.,0.
  if fixed!=None:u,v=1-fixed,fixed
  nav=[1];weights=[];changes=[];turn=0;y={};w=v
  for i in range(j+1,len(d)):
   weights.append(w);u*=a[i]/a[i-1];v*=1 if name=='idle' else b[i]/b[i-1]
   h=i-lag
   if h in signals:
    q=signals[h] if fixed==None else fixed
    if q!=w or d[h+1][5:7]=='01':
     if q!=w:changes.append([d[i],q])
     g=u+v;gross=2*abs(v/g-q);turn+=gross;w=q;g*=1-gross*bp;u,v=g*(1-w),g*w
   y.setdefault(d[i][:4],nav[-1]);nav.append(u+v)
  z=metric(nav);z.update(changes=changes,gross=turn,mean=statistics.mean(weights),active=sum(x>0 for x in weights),year={k:100*math.log(nav[max(i for i,t in enumerate(d) if t.startswith(k))-j]/base) for k,base in y.items()})
  if name=='switch':
   alt=[math.log(nav[i-j]/(a[i]/a[j]))*100 for i in range(j,len(d))]
   z['episodes']=[alt[d.index(end)-j]-alt[d.index(start)-j-1] for (start,_),(end,_) in zip(changes[::2],changes[1::2])]
  return z
 s=sim('switch')
 out[sc]=dict(A=sim('A',fixed=0),B=sim('B',fixed=.2),switch=s,matched=sim('matched',fixed=s['mean']),idle=sim('idle'),lag5=sim('lag5',5))
 for ticker in ["margin_mom_prior365","SPY"]:
  b=path(S,ticker);out[sc][ticker]=sim("switch")
 b=path(S,"margin_prior365")
 original=signals.copy();vals=list(signals.values());shift=[]
 for k in range(1,len(vals)):
  signals=dict(zip(original,vals[k:]+vals[:k]))
  shift.append(sim('placebo')['g'])
 signals=original
 out[sc]['shift']=shift
 assert abs(out[sc]['B']['g']-metric(mix(0))['g'])<1e-9
print(json.dumps(out,indent=2))
