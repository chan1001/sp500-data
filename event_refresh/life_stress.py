from life_check import *
def stress(tag):
 fn=functools.partial(pickcheck,tag);switch(fn)
 rows=[];years={}
 for label,rule,kw in [('main',0,{}),('30bp',0,dict(fee=.003)),('noGold',0,dict(gold=False)),('entry',1,{}),('flip',2,{})]:
  v,turn,_,_,miss,unk=compare(rule,12,**kw)
  rows.append([tag,label,*stats(v),turn/20,' '.join(sorted(miss)),' '.join(sorted(unk))])
  if label=='main':
   years[tag]=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
   for i in np.where(year&(d.year>=2005)&(d.year<=2024))[0]:
    a,b=[Counter(x(i)[0]) for x in [basepick,fn]]
    if a!=b: print(tag,d[i].year+1,[names[k] for k in (a-b).elements()],[names[k] for k in (b-a).elements()],flush=True)
 return rows,years
def placebo(seed):
 rng=np.random.default_rng(seed)
 @functools.lru_cache(None)
 def rand(i):
  o=ranks(i)[0]; j=np.searchsorted(ends,i); n=int(np.sum(np.any([ranks(t)[1][o[:6]]<=6 for t in ends[j-3:j]],axis=0)))
  z=rng.permutation(6)<n
  return baskets(np.r_[o[:6][np.argsort(-z.astype(int),kind='stable')],o[6:]])
 switch(rand)
 v,*_=compare(0,12)
 return stats(v)
if __name__=='__main__':
 with Pool(6) as w:
  res=w.map(stress,['reference','three','twice','last','thrice','default'])
  a=pd.DataFrame({k:v for _,x in res for k,v in x.items()})
  a.to_csv('life_stress_years.csv')
  columns='CAGR MDD early late ex2 worst worst5'.split()
  pd.DataFrame(sum([r for r,_ in res],[]),columns=['method','test']+columns+['turn','missing','unknown']).round(4).to_csv('life_stress.csv',index=False)
  results=w.map(placebo,range(200))
  pd.DataFrame(results,columns=columns).to_csv('life_placebo3.csv',index=False)
