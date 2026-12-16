from quality import *
rows=[]
for j,i in enumerate(ends):
 if not 2006<=d[i].year<=2024:continue
 buy=i+1;t=ends[j+3]+1
 def perf(ids):
  h=p[buy:t+1,list(ids)]
  lens=np.isfinite(h).cumprod(axis=0).sum(axis=0)
  return sum(h[l-1,n]/h[0,n]-1 if l else 0 for n,l in enumerate(lens))/6
 order=ranks(i)[0];fresh=perf(order[:6])
 for lag in [3,6,9]:
  old=list(basepick(ends[j-lag])[1])
  keep=[k for k in old if np.isfinite(p[i-149:i+1,k]).all()]
  fill=(keep+[k for k in order if k not in keep])[:6]
  rows.append([d[i].year,d[i].month,lag,6-len(keep),fresh,perf(keep),perf(fill)])
f=pd.DataFrame(rows,columns='year month lag slots fresh cash fill'.split())
f.to_csv('vacancy.csv',index=False)
for k,v in f.groupby('lag'):
 for label,h in [('all',v),('dec',v[v.month==k])]:
  a=h.groupby('year')[['fresh','cash','fill']].mean()*100
  diff=a.fresh-a['fill']
  print(k,label,(h.slots>0).sum(),a.mean().round(3).to_dict(),diff.mean(),diff.median(),sum(diff>0),diff.drop(diff.idxmax()).mean(),(a['fill']>a.cash+1e-7).sum(),(a['fill']<a.cash-1e-7).sum())
