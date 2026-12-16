import pandas as pd,numpy as np
a=pd.read_csv('life_stress_years.csv',index_col=0)
for col in a.columns[1:]:
 g=np.log1p(a[col])-np.log1p(a.reference)
 print(col,g.nlargest(2).index.tolist(),(g>1e-6).sum(),(g< -1e-6).sum(),np.expm1(np.log1p(a[[col,'reference']].drop(g.nlargest(2).index)).mean()).round(4).values)
print(a[['reference','three','twice']].round(3))
f=pd.read_csv('life_rank.csv'); print(f[(f['rank']==1)&(f.repeat==0)].groupby('ticker').gain.mean().round(2))
