import pandas as pd,numpy as np
q=pd.read_csv('quality.csv')
y=pd.read_csv('quality_years.csv',index_col=0)
for method,f in q.groupby('method',sort=False):
 gain=np.log1p(y[method+'12'])-np.log1p(y.base12)
 diff=f.CAGR.values-q.CAGR.values[:12]
 print(method, *f.iloc[0,2:9], np.round([f.CAGR.mean(),f.CAGR.std(ddof=0),(diff>0).sum(),(gain>1e-7).sum(),(gain<-1e-7).sum(),100*np.expm1((gain.sum()-gain.max())/19),f.early.mean(),f.late.mean(),f.MDD.mean()],2))
a=pd.read_csv('age.csv');print(a[(a.month==9)&(a.lag==9)].round(3).to_string(index=False))
