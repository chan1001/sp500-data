from quality import *
rows=[]
for j,i in enumerate(ends):
 if not 2006<=d[i].year<=2024:continue
 buy=i+1;t=ends[j+3]+1
 def perf(k):
  ids=list(basepick(ends[j-k])[1])
  h=p[buy:t+1,ids]
  lens=np.isfinite(h).cumprod(axis=0).sum(axis=0)
  gains=np.array([h[l-1,n]/h[0,n]-1 if l else 0 for n,l in enumerate(lens)])
  return gains.mean(),sum(lens<len(h)),set(ids)
 a,ma,new=perf(0)
 for lag in [3,6,9]:
  b,mb,old=perf(lag)
  rows.append([d[i].year,d[i].month,lag,len(old&new),a,b,a-b,ma+mb])
f=pd.DataFrame(rows,columns='year month lag overlap new old delta missing'.split())
f.to_csv('age.csv',index=False)
for k,v in f.groupby('lag'):
 for label,h in [('all',v),('dec',v[v.month==k]),('other',v[v.month!=k])]:
  yr=h.groupby('year').delta.mean()
  print(k,label,len(h),np.round([h.overlap.mean(),h.new.mean()*100,h.old.mean()*100,yr.mean()*100,yr.median()*100,(yr>0).sum(),h[h.missing==0].delta.mean()*100,len(h[h.missing==0]),yr.drop(yr.idxmax()).mean()*100,yr.iloc[:10].mean()*100,yr.iloc[10:].mean()*100],3))
