"""Calendar test without market exits, overlays, rates or gold. Same start years in all months."""
from pathlib import Path
exec(Path('stability.py').read_text().split('annual={};results=')[0])
rows=[]
for j,i in enumerate(ends):
 if d[i].year<2005 or d[i].year>2023:continue
 t=ends[j+12]+1
 ranks0,_=ranks(i)
 h=p[i+1:t+1,ranks0]
 # stop at first missing close; if untradeable at entry retain cash
 vals=np.ones(h.shape[1]); mask=np.isfinite(h).cumprod(axis=0).sum(axis=0)
 ok=mask>0
 vals[ok]=h[mask[ok]-1,np.where(ok)[0]]/h[0,ok]
 for k in [6,20,50]:
  top=vals[:k]
  rows.append([d[i].year,d[i].month,k,top.mean()-1,s[t]/s[i+1]-1,vals.mean()-1,
    top.mean()-vals.mean(),np.sort(top)[:-1].mean()-vals.mean(),sum(mask[:k]<len(h))])
x=pd.DataFrame(rows,columns=['year','month','k','ret','spy','pool','edge','drop','missing'])
x.to_csv('cohorts.csv',index=False)
print(x.groupby(['k','month'])[['edge','drop']].mean().round(3))
for k,z in x.groupby('k'):
 for label,months in [('dec',[12]),('autumn',[9,10,11,12])]:
  delta=z[z.month.isin(months)].groupby('year')[['edge','drop']].mean()-z[~z.month.isin(months)].groupby('year')[['edge','drop']].mean()
  print(k,label,'mean',delta.mean().values,'median',delta.median().values,'wins',(delta>0).sum().values,'halves',delta.iloc[:10].mean().values,delta.iloc[10:].mean().values)
