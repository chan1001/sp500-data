import pandas as pd,numpy as np
q=pd.read_csv('pure.csv');y=pd.read_csv('pure_logs.csv',index_col=0).loc['2006':]
rows=[]
for t,g in q.groupby('tag'):
 a=y[[t+str(i) for i in range(1,13)]]
 def diff(x):
  z=np.expm1(x.mean())*100
  return z.iloc[9:].mean()-z.iloc[:9].mean()
 gap=a.iloc[:,9:].mean(axis=1)-a.iloc[:,:9].mean(axis=1)
 ix=gap.nlargest(2).index
 rows.append([t,g.main.iloc[9],g.main.iloc[10],g.main.iloc[11],g.dd.iloc[11],diff(a),int(sum(gap>0)),','.join(i[:4] for i in ix),diff(a.drop(ix)),g.prior.iloc[9:].mean()-g.prior.iloc[:9].mean(),int((a.iloc[:,-1]>a.iloc[:,9]).sum())])
r=pd.DataFrame(rows,columns='tag oct nov dec decDD premium years omitted rest prior decWinsOct'.split()).round(3)
print(r.to_string(index=False));r.to_csv('pure_review.csv',index=False)
