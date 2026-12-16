from lifecycle import *
@functools.lru_cache(None)
def history(i):
 j=np.searchsorted(ends,i);o=ranks(i)[0][:6]
 ok=np.array([np.isin(o,ranks(t)[0]) for t in ends[j-3:j]])
 rep=np.any([ranks(t)[1][o]<=6 for t in ends[j-3:j]],axis=0)
 return ok.all(0),rep
def neutral(i):
 o=ranks(i)[0];ok,rep=history(i)
 head=o[:6].copy()
 head[ok]=head[ok][np.argsort(-rep[ok].astype(int),kind='stable')]
 return baskets(np.r_[head,o[6:]])
if __name__=='__main__':
 z=pd.read_csv('life_rank.csv');a=[];b=[]
 for row in z.itertuples():
  ok,rep=history(d.get_loc(row.date));a.append(ok[row.rank-1]);b.append(rep[row.rank-1])
 z['ok']=a;z['prior']=b;print(z.groupby(['ok','prior']).gain.agg(['mean','size']))
 for f in [z[z.ok],z[z.ok & (z['rank']!=1)]]:
  tab=f.groupby(['date','prior']).gain.mean().unstack().dropna();diff=tab[True]-tab[False]
  print(len(tab),tab.mean(),diff.mean(),(diff>0).mean())
 switch(neutral)
 r=[]
 for m in range(12,0,-1):
  v,*_=compare(0,m)
  r.append([m,*stats(v)])
 print(r[0],np.mean([x[1] for x in r]))
 pd.DataFrame(r,columns='month CAGR MDD early late ex2 worst worst5'.split()).to_csv('life_eligible.csv',index=False)
