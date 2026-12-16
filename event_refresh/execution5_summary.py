import pandas as pd
a=pd.read_csv('execution5.csv')
b=pd.read_csv('risk5.csv').set_index(['name','month'])
c=a.query('lag==1 and stress==0').set_index(['name','month'])
diff=(c.ann-b.ann).abs()
print('changed',(diff>0).sum(),diff[diff>0].groupby(level=0).size())
print('missing',a.missing.value_counts().head())
for f in 'NVRED':
 q=pd.DataFrame([r-c.loc[(n.replace(f,'') or 'base',m),['ann','dd','split']] for (n,m),r in c[['ann','dd','split']].iterrows() if f in n])
 print(f,q.mean().round(3).to_list(),(q.ann>0).sum(),(q.split<0).sum(),(q.split>0).sum())
rows=[]
for (l,s),t in a.groupby(['lag','stress']):
 w=t.set_index(['name','month'])[['ann','dd','deep','split','day','week','underwater']]
 for x,y in [('N','base'),('NV','N'),('NV','base'),('NVR','NV'),('NVRE','NVR'),('NVRED','NVRE'),('NVRED','base'),('NVRED','NV'),('NVD','NV')]:
  g=w.loc[x]-w.loc[y]
  rows.append([l,s,x,y,(g.ann>0).sum(),g.ann.mean(),g.dd.mean(),(g.dd>0).sum(),g.split.sum(),g.deep.sum()])
r=pd.DataFrame(rows,columns='lag stress model parent wins gain dd safer split deep'.split()).round(3)
r.to_csv('execution5_summary.csv',index=False)
print(r.query('lag==1 and stress==0 or lag==3 and stress==1').to_string(index=False))
print(a.query("month==12 and name in ['base','N','NV','NVR','NVRE','NVRED']").sort_values(['stress','lag']).to_string(index=False))
