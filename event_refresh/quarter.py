from convergence import *
variants=['raw','N','two','three','mean','blend','accel']
@functools.lru_cache(None)
def rankq(i,tag):
 o=ranks(i)[0].copy()
 if tag=='raw':return o
 if tag=='N':return ordered(i,o,'M_6_1')
 j=np.searchsorted(ends,i)
 x=np.stack([daily_rank(t)[o[:6]] for t in ends[j-2:j+1]]).astype(float)
 ok=(x<32767).all(0)
 a,b,c=x
 key={'two':((x<=6).sum(0)<2),'three':((x<=6).sum(0)<3),'mean':x.mean(0),'blend':(x.mean(0)+c)/2,'accel':~((a>b)&(b>c))}[tag]
 t=o[:6];t[ok]=t[ok][np.argsort(key[ok],kind='stable')]
 return o
def selectq(tag,i):return baskets(rankq(i,tag))
code=Path('convergence.py').read_text().split('def setup')[1].split('def trial')[0]
exec('def setup'+code.replace('choose(tag,a)','selectq(tag,a)').replace("ordered(a,ranks(a)[0],'M_6_1')","rankq(a,tag)"))
def runq(job):
 m,tag,r=job
 run=setup(('',tag,'21_40',0,r,0,''),m)
 x,t,tr,*_=run()
 y=pd.Series(x,index=d[start:]).resample('YE').last().pct_change().dropna()
 return [m,tag,r,*met(x),t/20,tr,met(run(fee=.003)[0])[0]],y
if __name__=='__main__':
 jobs=list((m,k,r) for m in range(12,0,-1) for k in variants for r in [0,1])
 with Pool(5) as pool:results=pool.map(runq,jobs)
 q=pd.DataFrame([a for a,b in results],columns='anchor tag refresh ann dd early late turn resets high'.split())
 y=pd.DataFrame({str(m)+k+str(r):b for (m,k,r),(a,b) in zip(jobs,results)})
 assert q.ann.iloc[2:4].tolist()==[25.66,26.43]
 q.to_csv('quarter.csv',index=False)
 y.to_csv('quarter_years.csv')
 for r in [0,1]:
  z=q[q.refresh==r].pivot(index='anchor',columns='tag',values='ann')
  for tag in variants:
   h=z[tag]-z.N;u=np.log1p(y['12'+tag+str(r)]);v=np.log1p(y['12N'+str(r)])
   ix=(u-v).nlargest(2).index
   print(r,tag,z[tag][12],round(h.mean(),3),sum(h>0),round(100*(np.exp(u.drop(ix).mean())-np.exp(v.drop(ix).mean())),3))
