import pandas as pd,numpy as np
y=pd.read_csv('final27_years.csv',index_col=0)
for a,b in [('NVRED','NVR'),('NVRED','long'),('long','NVR')]:
 g=y[a]-y[b]; print(a,b,sum(g>1e-8),sum(g< -1e-8),g.nlargest(5).index.tolist())
 for n in [1,2,3,5]:
  q=np.expm1(y.drop(g.nlargest(n).index).mean())*100;print(n,round(q[a]-q[b],3))
z=pd.read_csv('final27_joint.csv')
for k,t in z.groupby('key'):
 q=t.pivot(index='m',columns='model',values='ann');print(k,q.idxmax(axis=1).value_counts(),sum(q.NVRED>q.NVR),sum(q.NVR>q.base),sum(q.NVRED>q.base))
