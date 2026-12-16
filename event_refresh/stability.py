"""Exploratory only. Use frozen primitives and same data as calendar_audit.py."""
from test import *
import test as core
exec(Path("calendar_audit.py").read_text().split("if __name__")[0])
basepick=pick
ends=np.flatnonzero(month)
@functools.lru_cache(None)
def ranks(i):
 j=ends[np.searchsorted(ends,i)-12]
 ok=np.flatnonzero(u[i]&np.isfinite(p[j])&np.isfinite(p[i-149:i+1]).all(axis=0))
 order=ok[np.argsort(-p[i,ok]/p[j,ok],kind='stable')]
 assert list(basepick(i)[1])==list(order[:6])
 rank=np.full(len(names),float(len(ok)+1));rank[order]=np.arange(1,len(order)+1)
 return order,rank
def make(method):
 @functools.lru_cache(None)
 def choose(i):
  order,_=ranks(i)
  if method=='base':return basepick(i)
  if method=='skip': order=order[1:]
  if method=='persist':
   k=np.searchsorted(ends,i)
   score=np.mean([ranks(t)[1][order] for t in ends[k-3:k+1]],axis=0)
   order=order[np.argsort(score,kind='stable')]
  a=6 if method=='wide' else 3
  b=[];seen=set()
  for t in order:
   sector=sect.get(names[t],names[t])
   if sector not in seen:b.append(t);seen.add(sector)
   if len(b)==a:break
  return [{k:v*3/a for k,v in Counter(list(order[:a])+b).items()},{k:3/a for k in order[:2*a]}]
 return choose
def panel(method,fee=.001):
 core.pick=globals()['pick']=make(method)
 overlay.cache_clear()
 return np.array([sim(0,m,fee=fee)[0] for m in range(1,13)])
def mix(x,months):
 # Each sleeve starts equally funded. Equalise at the first close of each new year.
 selected=x[np.array(months)-1]; out=np.ones(x.shape[1])
 cuts=[0]+list(np.flatnonzero(year[start+1:end])+2)+[x.shape[1]-1]
 for a,b in zip(cuts,cuts[1:]):
  out[a:b+1]=out[a]*(selected[:,a:b+1]/selected[:,a,None]).mean(axis=0)
 return out
plans={'Dec':[12],'Mar':[3],'SepDec':[9,12],'Sep-Dec':[9,10,11,12],'Qtr':[3,6,9,12],'All':list(range(1,13))}
def stats(v):
 a=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
 return [*met(v),100*((1+a.drop(a.nlargest(2).index)).prod()**(1/18)-1),100*a.min(),100*((v[1260:]/v[:-1260]).min()**.2-1)]
def summarize(method,x):
 if method=='base':
  assert np.max(abs(x[-1]-pd.read_csv('main.csv')['0'].values))<1e-10
 for key,mo in plans.items():
  v=mix(x,mo)
  annual[method+'_'+key]=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
  results[method+'_'+key]=stats(v)
  if method=='base':
   print(key, np.round(stats(v),2),flush=True)
  y=np.array([stats(mix(x,[(m+j-1)%12+1 for m in mo])) for j in range(12)])
  rotate[method+'_'+key]=[np.min(y[:,0]),np.median(y[:,0]),np.max(y[:,0]),np.std(y[:,0]),np.min(y[:,1])]
 print(method,rotate[method+'_Dec'],flush=True)
annual={};results={};rotate={}
for method in ['base','skip','persist','wide','cost']:
 x=panel('base' if method=='cost' else method,.003 if method=='cost' else .001)
 summarize(method,x)
pd.DataFrame(annual).round(7).to_csv('annual_stability.csv')
pd.DataFrame(results,index=['CAGR','MDD','first10','last10','ex_best2','worst_year','worst1260_ann']).T.round(2).to_csv('stability.csv')
pd.DataFrame(rotate,index=['min','median','max','sd','worstDD']).T.round(2).to_csv('rotation.csv')
