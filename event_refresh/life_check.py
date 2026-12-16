from lifecycle import *
from multiprocessing import Pool
@functools.lru_cache(None)
def pickcheck(tag,i):
 j=np.searchsorted(ends,i)
 if month[i]:o=ranks(i)[0]
 else:
  prev=d.searchsorted(d[i]-pd.DateOffset(years=1),side="right")-1
  ok=np.flatnonzero(u[i]&np.isfinite(p[prev])&np.isfinite(p[i-149:i+1]).all(axis=0))
  o=ok[np.argsort(-p[i,ok]/p[prev,ok],kind="stable")]
 n={'last':1,'three':3,'six':6}.get(tag,12)
 c=sum((ranks(t)[1][o[:6]]<=6).astype(int) for t in ends[j-n:j])
 z=c if tag=='count' else (c>=dict(twice=2,thrice=3).get(tag,1)).astype(int)
 ordered=np.r_[o[:6][np.argsort(-z,kind='stable')],o[6:]]
 b=baskets(ordered)
 assert b[1]==basepick(i)[1]
 if tag in ['A','B']:
  unchanged=o if tag=='B' else ordered
  changed=o if tag=='A' else ordered
  b[0]=dict(Counter(unchanged[:3])+Counter(baskets(changed)[0])-Counter(changed[:3]))
  assert sum(b[0].values())==6
 if tag=='blend':return select('base+repeat',i)
 if tag=='reference':return basepick(i)
 if tag=="default" and month[i]:assert b==select('repeat',i)
 return b
def calc(tag):
 switch(functools.partial(pickcheck,tag))
 rows=[]
 for m in range(12,0,-1):
  v,*_=compare(0,m)
  rows.append([tag,m,*stats(v)])
 if tag in ['default','reference','blend']:
  for label,kw in [('30bp',dict(fee=.003)),('noGold',dict(gold=False)),('reenter',{}),('top',dict(top=True))]:
   v,*_=compare(int(label=='reenter'),12,**kw)
   rows.append([tag,label,*stats(v)])
 return rows
if __name__=='__main__':
 with Pool(5) as w:r=w.map(calc,['reference','default','last','three','six','twice','thrice','count','A','B','blend'])
 df=pd.DataFrame(sum(r,[]),columns='method month CAGR MDD early late ex2 worst worst5'.split())
 df.round(5).to_csv('life_check.csv',index=False)
 for key,z in df.groupby('method'):
  print(key,np.round(z.iloc[0,2:].astype(float).values,2),z.CAGR.iloc[:12].mean(),(z.CAGR.iloc[:12].values>df.CAGR.iloc[:12].values).sum())
 print(df.iloc[[not isinstance(t,int) for t in df.month]].round(2))
