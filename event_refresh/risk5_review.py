import pandas as pd
z=pd.read_csv('risk5.csv').set_index(['name','month'])
assert len(z)==384
print(z.xs(12,level=1).loc[['base','N','NV','NVR','NVRE','NVRED','ND']].round(3).to_string())
rows=[]
for f in 'NVRED':
 ds=[]
 for (a,m),row in z.iterrows():
  if f not in a:continue
  b=a.replace(f,'') or 'base'
  ds.append(row-z.loc[(b,m)])
 q=pd.DataFrame(ds)
 assert len(q)==192
 rows.append([f,*q.mean(),(q.ann>0).sum(),(q.dd>0).sum(),(q.split<0).sum(),(q.split>0).sum()])
a=pd.DataFrame(rows,columns=['factor',*z.columns,'win','safer','fewer','more']).round(4)
print(a.to_string(index=False));a.to_csv('risk5_review.csv',index=False)
