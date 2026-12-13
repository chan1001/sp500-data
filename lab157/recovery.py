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
D=X['date'];P=X['spy'];L=X['lock_nav'];W=X['lock_target_exposure'];M=X['spy_ma200']
assert D[-len(d):]==d and X['signal'][:-1]==X['execution'][1:]
def ret(v,l,r):return 100*(v[r]/v[l]-1)
episodes=[]
for i in range(2,len(D)):
 if W[i]==0 and W[i-1]>0:
  e=next(k for k in range(i+1,len(D)) if W[k]>0)
  t=min(range(i-1,e),key=P.__getitem__)
  episodes.append(dict(start=D[i],end=D[e],trough=D[t],days=e-i,spy=ret(P,i-1,e-1),rebound=ret(P,t,e-1),lock=ret(L,i-1,e-1),next21=ret(L,e-1,e+20),spy21=ret(P,e-1,e+20)))
def test(A,B,bp):
 start=len(D)-len(A);u=1;v=w=0;z=[1];events=[];active=0
 for h in range(1,len(A)):
  i=h+start;active+=int(w>0)
  u*=A[h]/A[h-1];v*=B[h]/B[h-1]
  q=.2 if W[i]==0 and P[i-1]>M[i-1] else 0
  if q!=w:
   g=u+v;g-=2*bp*abs(v-g*q);u=g*(1-q);v=g*q;w=q
   if q:events.append([D[i],g/A[h]])
   else:
    t,k=events[-1];events[-1]=[t,D[i],100*math.log(g/A[h]/k)+100*math.log(1-.4*bp)]
  z.append(u+v)
 def calc(l,h):
  dates=D[l:h];a=A[l-start:h-start];b=z[l-start:h-start];r=metric(a,dates);s=metric(b,dates)
  return [r['g'],s['g'],r['deep'][3],s['deep'][3],100*math.log(b[-1]/b[0]*a[0]/a[-1])]
 ans=dict(all=calc(start,len(D)),events=events,active=active)
 assert abs(sum(x[2] for x in events)-ans['all'][-1])<1e-7
 for l,h in [(2000,2002),(2008,2008),(2009,2009),(2000,2009),(2010,2025),(2020,2020),(2022,2022)]:
  if l<=int(D[start][:4]):continue
  ans[str(l)+'-'+str(h)]=calc(next(i for i,t in enumerate(D) if int(t[:4])==l)-1,next((i for i,t in enumerate(D) if int(t[:4])>h),len(D)))
 return ans
out={'episodes':episodes}
for sc in ['primary','cost30','unresolved_zero']:
 bp=.003 if sc=='cost30' else .001
 if sc!='unresolved_zero':out['LOCK_'+sc]=test(L,P,bp)
 out['A_'+sc]=test(path(C,'RSI70_candidate_missing_defer__dynamic_vote'),path(C,'SPY'),bp)
sc="primary"
out["LOCK_free"]=test(L,P,0)
out["A_free"]=test(path(C,"RSI70_candidate_missing_defer__dynamic_vote"),path(C,"SPY"),0)
print(json.dumps(out,indent=2))
