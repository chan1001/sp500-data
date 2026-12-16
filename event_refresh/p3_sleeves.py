from p3_strategy import *
def runparts(tag):
 @functools.lru_cache(None)
 def parts(i):
  o=ranks(i)[0];ok,rep=history(i)
  h=o[:6].copy();h[ok]=h[ok][np.argsort(-rep[ok].astype(int),kind='stable')]
  a=Counter(o[:3]);an=Counter(h[:3]);b=Counter(basepick(i)[0])-a;bn=Counter(neutral(i)[0])-an
  if tag=='A':wt=an+b
  if tag=='B':wt=a+bn
  if tag=='half':wt={k:v/2 for k,v in (a+b+an+bn).items()}
  assert sum(wt.values())==6
  return [dict(wt),basepick(i)[1]]
 switch(parts);out=[]
 for m in range(12,0,-1):
  v,*_=compare(0,m)
  out.append([tag,m,*stats(v)])
 return out
if __name__=='__main__':
 with Pool(3) as pool:res=pool.map(runparts,['A','B','half'])
 f=pd.DataFrame(sum(res,[]),columns='tag month CAGR MDD early late ex2 worst worst5'.split())
 f.to_csv('p3_sleeves.csv',index=False)
 z=pd.read_csv('p3_strategy.csv');a=z[(z.tag=='base')&(z.policy=='normal')]
 for k,g in f.groupby('tag'):print(k,g.iloc[0].values,g.CAGR.mean(),sum(g.CAGR.values>a.CAGR.values))
