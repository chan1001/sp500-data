from lifecycle import *
z=pd.read_csv('life_rank.csv')
for w in [1,3,6,12]:
 labels=[]
 for row in z.itertuples():
  i=d.get_loc(row.date);j=np.searchsorted(ends,i);k=idx[row.ticker]
  labels.append(int(any(ranks(t)[1][k]<=6 for t in ends[j-w:j])))
 z['prior']=labels
 t=z.groupby(['date','prior']).gain.mean().unstack().dropna()
 g=t[1]-t[0]
 print(w,len(g),t.mean().values,g.mean(),g.median(),(g>0).mean(),g.groupby(g.index.str[:4]).mean().gt(0).sum())
 if w==3:
  print(z.groupby(['rank','prior']).gain.agg(['size','mean']))
  print('no gap',z[~z.gap].groupby(['date','prior']).gain.mean().unstack().dropna().mean())
  for yr in [2010,2020]:
   i=np.where(year&(d.year==yr))[0][0]
   print(d[i],[(names[k],sum(ranks(t)[1][k]<=6 for t in ends[np.searchsorted(ends,i)-3:np.searchsorted(ends,i)]),basepick(i)[0].get(k,0)) for k in ranks(i)[0][:6]])
