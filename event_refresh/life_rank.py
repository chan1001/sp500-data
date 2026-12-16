from lifecycle import *
rows=[]
for j,i in enumerate(ends):
 if not 2005<=d[i].year<=2023:continue
 g=groups(i);o=ranks(i)[0][:6]
 t=ends[j+12]+1
 for k,x in enumerate(o):
  h=p[i+1:t+1,x];l=np.isfinite(h).cumprod().sum()
  rows.append([str(d[i].date()),k+1,names[x],int(x in g['repeat']),h[l-1]/h[0]-1 if l else 0,l<len(h)])
f=pd.DataFrame(rows,columns='date rank ticker repeat gain gap'.split())
f.to_csv('life_rank.csv',index=False)
print(f.groupby(['rank','repeat']).gain.agg(['mean','size']).round(3))
for name,z in [('all',f),('clean',f[~f.gap]),('limited',f.assign(gain=f.gain.clip(upper=1))),('outside',f[~f.date.str[:4].isin(['2020','2009'])])]:
 X=pd.get_dummies(z[['rank','date']].astype(str),drop_first=True,dtype=float)
 X=np.column_stack([np.ones(len(z)),X,z['repeat']])
 print(name,np.linalg.lstsq(X,z.gain,rcond=None)[0][-1])
