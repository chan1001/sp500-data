from pathlib import Path
exec(Path('stability.py').read_text().split('annual={};results=')[0])
original=make
@functools.lru_cache(None)
def daily(i):
 k=d.searchsorted(d[i]-pd.DateOffset(years=1),side='right')-1
 if month[i]:k=ends[np.searchsorted(ends,i)-12]
 ok=np.flatnonzero(u[i]&np.isfinite(p[k])&np.isfinite(p[i-149:i+1]).all(axis=0))
 order=ok[np.argsort(-p[i,ok]/p[k,ok],kind='stable')]
 x=np.full(len(names),len(order)+1.)
 x[order]=np.arange(1,len(order)+1)
 return x
def make(method):
 @functools.lru_cache(None)
 def choose(i):
  order,_=ranks(i)
  if method=='union':
   j=np.searchsorted(ends,i)
   z=[basepick(t) for t in ends[j-3:j+1]]
   out=[]
   for mode in range(2):
    wt=Counter()
    for baskets in z:wt.update(baskets[mode])
    out.append({k:v/4 for k,v in wt.items() if k in order})
   return out
  if method=='price':
   k=ends[np.searchsorted(ends,i)-12]
   q=np.nanmean(p[i-19:i+1,order],axis=0)/np.nanmean(p[k-19:k+1,order],axis=0)
   score=-q
  else:
   score=np.mean([daily(t)[order] for t in range(i-19,i+1)],axis=0)
  order=order[np.argsort(score,kind='stable')]
  b=[];seen=set()
  for t in order:
   sec=sect.get(names[t],names[t])
   if sec not in seen:b.append(t);seen.add(sec)
   if len(b)==3:break
  return [dict(Counter(list(order[:3])+b)),dict(Counter(order[:6]))]
 return choose
for method in ['rank20','price','union']:
 x=panel(method)
 print(method,flush=True)
 for m,v in enumerate(x):print(m+1, np.round(stats(v),2),flush=True)
 print('dispersion',np.std([stats(v)[0] for v in x]),np.median([stats(v)[0] for v in x]),flush=True)
