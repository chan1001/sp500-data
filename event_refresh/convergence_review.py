import pandas as pd,numpy as np
y=np.log1p(pd.read_csv('convergence_years.csv',index_col=0))
z=pd.read_csv('convergence.csv').set_index(['model','anchor'])
assert y.shape==(20,168) and y.notna().all().all()
rows=[]
for pair in 'N/base V/base NV/base NV/N N42/NV BV/NV DV/NV NVd/NV NVr/NV NVe/NV NVre/NV NVdre/NV NVdre/NVre Nr/N Ne/N'.split():
 a,b=pair.split('/')
 x,r=y[a+'12'],y[b+'12']
 g=x-r
 k=g.nlargest(2).index
 h=z.loc[a].iloc[:,:13]-z.loc[b].iloc[:,:13]
 delta=lambda x,r:100*(np.exp(x.mean())-np.exp(r.mean()))
 v=[delta(y[a+str(i)],y[b+str(i)]) for i in range(1,13)]
 rows.append([pair,sum(i>1e-7 for i in v),np.mean(v),(h.fee30>0).sum(),(h.MDD>0).sum(),h.MDD.mean(),'/'.join(i[:4] for i in k),delta(x.drop(k),r.drop(k)),*[delta(x.iloc[i:i+5],r.iloc[i:i+5]) for i in range(0,20,5)]])
t=pd.DataFrame(rows,columns='pair wins mean feeWins ddWins meanDD omit rest block06 block11 block16 block21'.split()).round(3)
print(t.to_string(index=False))
t.to_csv('convergence_review.csv',index=False)
