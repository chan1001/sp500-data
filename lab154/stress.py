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
D=list(csv.DictReader(gzip.open('lab24/results/path_20/nav.csv.gz' if os.path.exists('lab24') else 'p4','rt')))
assert [x['date'] for x in D]==d
import base64
bridge=base64.b64decode(json.load(open('evidence/sl03b2_frozen_target_bridge.json'))['base64']) if os.path.exists('evidence') else open('bridge.gz','rb').read()
targets={e:sum(x[1] for x in w) for _,e,w in json.loads(gzip.decompress(bridge))['rows']}
X=json.loads(gzip.decompress(base64.b64decode(json.load(open("evidence/sl02b_frozen_state_bridge.json"))["base64"]) if os.path.exists("evidence") else open("state.gz","rb").read()))
assert all(abs(X['lock_target_exposure'][i]-targets[t])<1e-8 for i,t in enumerate(X['date']) if i)
def trial(date,A,B,bp,w,skip=0,delay=1):
 u,v=1.,0.;z=[1];q=0;changes=[];sched={}
 for i in range(skip,len(date)-1):
  if date[i][:7]!=date[i+1][:7]:sched[i+delay]=(w if targets[date[i+1]]==0 else 0,date[i+1][5:7]=='01')
 for i in range(1,len(date)):
  u*=A[i]/A[i-1];v*=B[i]/B[i-1]
  if i in sched:
   t,jan=sched[i]
   if q!=t or jan:
    if q!=t:changes.append([date[i],t])
    gross=u+v;net=gross-2*bp*abs(v-gross*t);q=t;u,v=net*(1-t),net*t
  z.append(u+v)
 def part(l,h):
  i=date.index(l);k=date.index(h)+1;r=metric(z[i:k],date[i:k]);r['total']=100*(z[k-1]/z[i]-1);return r
 r={'all':part(date[0],date[-1]),'changes':changes}
 for start,end in [(2000,2002),(2008,2008),(2000,2009),(2010,2025),(2020,2020),(2022,2022)]:
  if start<=int(date[0][:4]):continue
  r[str(start) if start==end else str(start)+'-'+str(end)]=part(max(t for t in date if int(t[:4])==start-1),max(t for t in date if int(t[:4])==end))
 return r
out={}
for sc in ['primary','cost30','unresolved_zero']:
 for mode in ['cash','dynamic_vote']:
  a=path(C,'RSI70_candidate_missing_defer__'+mode);b=path(C,'SPY')
  for w in [0,10,20,30]:
   out[sc,mode,w]=trial(d,a,b,.003 if sc=='cost30' else .001,w/100,0 if '--direct' in __import__('sys').argv else 199)
 if sc=='primary' and '--direct' not in __import__('sys').argv:assert abs(out[sc,'dynamic_vote',20]['all']['g']-25.07463243683685)<1e-8
for w in [0,10,20,30]:
 out['fixture','LOCK',w]=trial(X['date'],X['lock_nav'],X['spy'],.001,w/100,1)
print(json.dumps({'_'.join(map(str,k)):v for k,v in out.items()},indent=1))
