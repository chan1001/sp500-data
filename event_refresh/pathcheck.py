from rankboundary import episodes
from quarter import *
tags=['N','breadth','repair','duration','fade']
@functools.lru_cache(None)
def features(i):
 j=ends.searchsorted(i);o=ranks(i)[0][:6];h=p[ends[j-12]:i+1,o]
 dd=h/np.maximum.accumulate(h,axis=0)-1
 r=np.diff(np.log(h),axis=0)
 # share of positive log moves outside best five days
 up=np.maximum(r,0);b=1-np.sort(up,axis=0)[-5:].sum(0)/np.maximum(1e-10,up.sum(0))
 t=np.arange(len(h))[:,None];age=t-np.maximum.accumulate(np.where(dd>=0,t,0),axis=0)
 return dict(breadth=b,repair=-np.sqrt(np.mean(dd**2,axis=0)),duration=-age.mean(0))
@functools.lru_cache(None)
def rankq(i,tag):
 o=ranks(i)[0];v=ordered(i,o,'M_6_1')
 if tag in ['N','fade']:return v
 ok,repeat=history(i);f=features(i)[tag]
 for flag in [True,False]:
  ids=np.flatnonzero(ok&(repeat==flag))
  loc=np.flatnonzero(np.isin(v[:6],o[ids]))
  if len(ids)>1 and np.isfinite(f[ids]).all():
   v[loc]=o[ids[np.argsort(-f[ids],kind='stable')]]
 assert set(v[:6])==set(o[:6])
 return v
def selectq(tag,i):return baskets(rankq(i,tag))
@functools.lru_cache(None)
def fading(i,k):
 j=ends.searchsorted(i)
 assert ends[j]==i
 return all(p[t,k]/p[t-63,k]<s[t]/s[t-63] for t in ends[j-1:j+1])
exec('def setup'+code.replace('choose(tag,a)','selectq(tag,a)').replace("ordered(a,ranks(a)[0],'M_6_1')","rankq(a,tag)").replace('k:f*w[k]/6','k:f*w[k]/6*(.5 if tag=="fade" and fading(i,k) else 1)'))
def trialpath(job):
 m,k,r=job
 run=setup(('',k,'21_40',0,r,0,''),m)
 x,t,n,_,miss,_=run()
 y0=pd.Series(x,index=d[start:]).resample('YE').last().pct_change().dropna()
 return [m,k,r,*met(x),*episodes(x),t/20,n,*met(run(fee=.003)[0])[:2],','.join(sorted(miss))],y0
if __name__=='__main__':
 jobs=[(m,k,r) for m in range(12,0,-1) for k in tags for r in [0,1]]
 with Pool(5) as pool:res=pool.map(trialpath,jobs)
 q=pd.DataFrame([a for a,b in res],columns='month tag R ann dd early late deep split turn resets high highDD gaps'.split())
 y0=pd.DataFrame({str(m)+k+str(r):b for (m,k,r),(a,b) in zip(jobs,res)})
 old=pd.read_csv('quarter_years.csv',index_col=0)
 for col in y0:
  if col in old:assert np.abs(old[col].values-y0[col].values).max()<1e-9
 q.to_csv('pathcheck.csv',index=False);y0.to_csv('pathcheck_year.csv')
 print(q.head(10).to_string(index=False))
 rows=[]
 for r in [0,1]:
  z=q[q.R==r].set_index(['tag','month']).drop(columns='gaps')
  for k in tags[1:]:
   delta=z.loc[k]-z.loc['N'];u,v=[np.log1p(y0['12'+n+str(r)]) for n in [k,'N']]
   ix=(u-v).nlargest(2).index
   rows.append([r,k,delta.ann.mean(),sum(delta.ann>0),sum(delta.high>0),delta.dd.mean(),sum(delta.dd>0),delta.deep.sum(),delta.split.sum(),','.join(x.strftime('%Y') for x in ix),100*(np.exp(u.drop(ix).mean())-np.exp(v.drop(ix).mean()))])
 w=pd.DataFrame(rows,columns='R tag gain wins highwins dd safer deep split omit rest'.split()).round(3)
 print(w.to_string(index=False));w.to_csv('pathcheck_review.csv',index=False)
