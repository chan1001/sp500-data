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
 x=[path(C,k+'__'+mode) for mode in ['cash','dynamic_vote'] for k in ['LOCK','RSI70_candidate_missing_defer']]
 a=x[3];b=path(S,'margin_prior365')
 full=list(map(metric,x));full.extend([metric(path(C,'SPY')),metric(path(S,'raw_all'))])
 pair=[metric(a[j:])]+[metric(mix(i)) for i in [0,1,5]]
 for i,h in enumerate(full[:4]):
  ref=json.load(open(paths[3]))['rows'][sc][str(i)]
  assert abs(h['g']-ref['g'])<1e-8 and abs(h['deep'][3]-ref['m'])<1e-8
 for i,name in enumerate(['core','margin_prior365']):
  ref=next(r for r in json.load(open(paths[2]))['rows'] if r['mode']=='dynamic_vote' and r['sc']==sc and r['name']==name)
  assert abs(pair[i]['g']-ref['g'])<1e-8 and abs(pair[i]['deep'][3]-ref['dd'])<1e-8
 years={}
 for y in range(2021,2026):
  l=next(i for i,t in enumerate(d) if t.startswith(str(y)))-1
  h=max(i for i,t in enumerate(d) if t.startswith(str(y)))+1
  years[y]=[metric(series[l-j:h-j],d[l:h]) for series in (a[j:],mix(0))]
 out[sc]=dict(full=full,pair=pair,years=years)
print(json.dumps(out,indent=2))
