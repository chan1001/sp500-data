from frequency import *
rows=[]
for j,i in enumerate(ends):
 if not 2001<=d[i].year<=2023:continue
 for k,x in enumerate(ranks(i)[0][:6]):
  z,w,m=[series(i,h)[:,x] for h in 'DWM']
  if max(z.max(),w.max(),m.max())==32767:continue
  h=p[i+1:ends[j+12]+2,x];l=np.isfinite(h).cumprod().sum()
  rows.append([d[i],k+1,names[x],sum(z<=6),sum(w<=6),sum(m<=6),h[l-1]/h[0]-1 if l else 0,l<len(h)])
f=pd.DataFrame(rows,columns='date rank ticker days weeks months gain miss'.split())
res=[]
for a,b in [(2001,2004),(2005,2014),(2015,2023),(2005,2023)]:
 h=f[f.date.dt.year.between(a,b)]
 for k,n in [('months',1),('months',2),('weeks',3),('weeks',6),('days',5),('days',15),('days',30)]:
  tab=h.groupby(['date',h[k]>=n]).gain.mean().unstack().dropna()
  g=(tab[True]-tab[False])*100
  res.append([a,b,k,n,len(tab),tab[True].mean()*100,tab[False].mean()*100,g.mean(),g.median(),(g>0).mean()*100])
t=pd.DataFrame(res,columns='start end unit threshold pairs yes no delta median win'.split())
print(t.round(2).to_string(index=False));t.to_csv('freq_pairs.csv',index=False)
# Within date and exact 5-day occupancy bins
for width in [5,10,15]:
 h=f[f.date.dt.year>=2005]
 tab=h.groupby(['date',h.days//width,h.months>0]).gain.mean().unstack().dropna()
 print('similar duration',width,len(tab),((tab[True]-tab[False])*100).mean())
