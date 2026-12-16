from quality import *
funcs={m:choose_fn(m) for m in methods}
rows=[]
for j,i in enumerate(ends):
 if not 2005<=d[i].year<=2023:continue
 for offset in [0,3,6,9]:
  if offset and d[i].month!=12:continue
  buy=ends[j+offset]+1
  for horizon in ([12] if not offset else [12-offset]):
   t=ends[j+offset+horizon]+1
   def perf(ids):
    h=p[buy:t+1,list(ids)]
    lens=np.isfinite(h).cumprod(axis=0).sum(axis=0)
    gains=np.array([h[l-1,k]/h[0,k]-1 if l else 0 for k,l in enumerate(lens)])
    return gains.mean(),np.sort(gains)[:-1].mean(),sum(lens<len(h))
   base=funcs['base'](i)[1];b,trim,miss=perf(base)
   for m in (methods if not offset else ['base']):
    ids=funcs[m](ends[j+offset])[1];a,tr,mss=perf(ids)
    rows.append([d[i].year,d[i].month,offset,m,len(set(ids)&set(base)),a,b,a-b,tr-trim,miss,mss])
f=pd.DataFrame(rows,columns='year month delay method overlap new old delta trimmed miss_old miss_new'.split())
f.to_csv('matched.csv',index=False)
for (off,m),v in f.groupby(['delay','method']):
 yr=v.groupby('year').delta.mean()
 print(off,m,np.round([v.overlap.mean(),v.new.mean()*100,v.old.mean()*100,yr.mean()*100,yr.median()*100,v.trimmed.mean()*100,(yr>1e-9).sum(),v.miss_old.sum(),v.miss_new.sum()],2))
