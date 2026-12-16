import numpy as np,pandas as pd
a=pd.read_csv('p3_annual.csv',index_col=0)
def get(k):return np.log1p(a[[k+'_'+str(i) for i in range(1,13)]].values)
b=get('base_normal')
for k in ['p3_normal','neutral_normal','neutral_easy','neutral_split','neutral_none']:
 c=get(k);g=c-b
 print(k,'win anchors',(g.mean(0)>0).sum(),'mean log gain by year',np.round(g.mean(1)*100,2),'year wins',(g.mean(1)>0).sum())
 print('noDec mean',np.expm1(g[:,:11].mean())*100,'anchor gains',np.round(np.expm1(g.mean(0))*100,2))
 print('dec wins',sum(g[:,-1]>1e-6),sum(g[:,-1]<-1e-6))
 for j in [1,2,3]:
  ids=np.argsort(-g[:,-1])[:j]
  print(a.index[ids].tolist(),np.round(np.expm1(np.delete(np.c_[b[:,-1],c[:,-1]],ids,axis=0).mean(0))*100,3))
 rng=np.random.default_rng(420)
 ids=(rng.integers(20,size=(20000,10,1))+np.arange(2))%20
 for h in [g[:,-1],g.mean(1)]:print('block ratio',np.round(np.percentile(np.expm1(h[ids].mean((1,2)))*100,[2.5,50,97.5]),2))
