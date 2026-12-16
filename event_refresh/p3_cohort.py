from p3_strategy import *
rows=[]
for j,i in enumerate(ends):
 if not 2001<=d[i].year<=2024 or j+12>=len(ends) or ends[j+12]>=end:continue
 ok,rep=history(i);o=ranks(i)[0][:6];sig=signals(i)
 for k,x in enumerate(o):
  if not ok[k]:continue
  prev=ranks(ends[j-1])[1][x]
  a=np.log(p[i,x]/p[ends[j-1],x]);b=np.log(p[ends[j-13],x]/p[ends[j-12],x])
  h=p[i+1:ends[j+12]+2,x];l=np.isfinite(h).cumprod().sum()
  rows.append([str(d[i].date()),names[x],k+1,int(rep[k]),prev,a,b,int(sig['price'][k]),int(sig['roll'][k]),h[l-1]/h[0]-1 if l else 0,l<len(h)])
f=pd.DataFrame(rows,columns='date ticker rank repeat prev current oldbase price roll gain gap'.split())
f['yr']=f.date.str[:4].astype(int)
f['speed']=pd.cut(f.prev,[0,6,20,50,100,1000])
def contrast(z,k):
 a=z.groupby(['date',k]).gain.mean().unstack().dropna()
 g=(a[1]-a[0])*100;print(k,len(g),np.round(a.mean().values*100,2),round(g.mean(),2),round(g.median(),2),round((g>0).mean(),3))
 return g
for a,b in [(2001,2004),(2005,2014),(2015,2023),(2005,2023),(2024,2024)]:
 z=f[f.yr.between(a,b)]
 print(a,b);g=contrast(z,'repeat')
 if (a,b)!=(2005,2023):continue
 for k in ['price','roll']:contrast(z,k)
 print(z.groupby('speed',observed=True).gain.agg(['size','mean','median']))
 new=z[z.repeat==0].copy()
 new['dominant']=(new.current>new.oldbase).astype(int)
 print(new.groupby('dominant').gain.agg(['size','mean','median']))
 contrast(new,'dominant')
 print('buckets',new.groupby(['price','roll']).gain.agg(['size','mean','median']))
 # clustered uncertainty by resampling 2 formation years together
 def boot(v):
  rng=np.random.default_rng(407)
  ids=(rng.integers(len(v),size=(20000,(len(v)+1)//2,1))+np.arange(2))%len(v)
  return np.percentile(v[ids.reshape(20000,-1)[:,:len(v)]].mean(axis=1),[2.5,50,97.5])
 print('blocks',boot(g.groupby(g.index.str[:4]).mean().values))
 print('exclude first',end=' ');contrast(z[z['rank']!=1],'repeat')
 print('cap gains',end=' ');contrast(z.assign(gain=z.gain.clip(upper=1)),'repeat')
 print('nonoverlap formations',end=' ');contrast(z[z.date.str[5:7]=='12'],'repeat')
 print('remove missing',end=' ');contrast(z[~z.gap],'repeat')
 print('drop key years',end=' ');contrast(z[~z.yr.isin([2010,2020])],'repeat')
f.to_csv('p3_names.csv',index=False)
