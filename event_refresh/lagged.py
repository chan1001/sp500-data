from quality import *
def lagpick(lag):
 @functools.lru_cache(None)
 def fn(i):
  j=np.searchsorted(ends,i)
  orig=basepick(ends[j-lag])
  live=set(ranks(i)[0])
  return [{k:v for k,v in b.items() if k in live} for b in orig]
 return fn
rows=[]
for lag in [3,6,9]:
 switch(lagpick(lag))
 for m in range(12,0,-1):
  v,turn,tr,ev,miss,unk=compare(0,m)
  rows.append([lag,m,*stats(v),turn/20,' '.join(sorted(miss)),' '.join(sorted(unk))])
 f=pd.DataFrame(rows,columns='lag month CAGR MDD early late ex2 worst worst5 turn missing unknown'.split())
 f.round(4).to_csv('lagged.csv',index=False)
 print(lag,rows[-12],f.CAGR.iloc[-12:].mean(),flush=True)
