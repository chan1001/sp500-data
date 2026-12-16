from p3_strategy import *
def stress(tag):
 switch(functools.partial(choose_p3,tag))
 first=np.where(year&(d.year==2000))[0][0]
 v,*_=compare(0,12,first=first,gold=False)
 print('nogold',tag,[(a,b,round(100*((v[d.searchsorted(str(b+1))-1-first]/v[d.searchsorted(str(a))-1-first])**(1/(b-a+1))-1),2)) for a,b in [(2001,2005),(2006,2025),(2001,2025)]])
def variants(k):
 @functools.lru_cache(None)
 def custom(i):
  o=ranks(i)[0];h=o[:6].copy();ok,rep=history(i)
  if k=='fix1':ok[0]=False
  if k=='dropnew':rep=ok;ok=np.ones(6,bool)
  if k=='onlynew':return pickcheck('three',i) if not ok.all() else basepick(i)
  if k=='fullonly' and not ok.all():return basepick(i)
  if k=='nofailed' and d[i].year in (2010,2020):return basepick(i)
  h[ok]=h[ok][np.argsort(-rep[ok].astype(int),kind='stable')]
  return baskets(np.r_[h,o[6:]])
 switch(custom)
 rows=[]
 for m in range(12,0,-1):
  v,*_=compare(0,m)
  rows.append([k,m,*stats(v)])
 return rows
def placebo(seed):
 rng=np.random.default_rng(seed)
 @functools.lru_cache(None)
 def fn(i):
  o=ranks(i)[0];h=o[:6].copy();ok,rep=history(i)
  z=rng.permutation(rep[ok])
  h[ok]=h[ok][np.argsort(-z.astype(int),kind='stable')]
  return baskets(np.r_[h,o[6:]])
 switch(fn);return stats(compare(0,12)[0])
if __name__=='__main__':
 for k in ['base','neutral','p3']:stress(k)
 for i in ends[(d.year[ends]>=2005)&(d.year[ends]<2025)&(d.month[ends]==12)]:
  a,b=[Counter(choose_p3(tag,i)[0]) for tag in ['base','neutral']]
  if a!=b:print(d[i].year+1, [names[x] for x in (a-b).elements()],[names[x] for x in (b-a).elements()])
 with Pool(6) as w:
  r=w.map(variants,['fix1','dropnew','onlynew','fullonly','nofailed'])
  f=pd.DataFrame(sum(r,[]),columns='tag month CAGR MDD early late ex2 worst worst5'.split())
  f.to_csv('p3_stress.csv',index=False)
  print(f[f.month==12].round(2));print(f.groupby('tag').CAGR.mean(),flush=True)
  res=w.map(placebo,range(200))
  pd.DataFrame(res,columns=f.columns[2:]).to_csv('p3_random.csv',index=False)
