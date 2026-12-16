from rankboundary import *
import rankboundary as rb
old=rb.swap
base=pd.read_csv('rankboundary.csv').query("tag=='N' and refresh==1").set_index('month')
def diagnostic(job):
 m,t=job
 def filtered(i,tag):
  z=old(i,tag)
  if not z:return None
  b=min(end,ends[min(len(ends)-1,ends.searchsorted(i)+12)]+1)
  return z if np.isfinite(p[i+1:b+1,ranks(i)[0][list(z)]]).all() else None
 rb.swap=filtered;rb.rankq.cache_clear()
 x=setup(('',t,'21_40',0,1,0,''),m)()[0]
 return [m,t,met(x)[0],met(x)[0]-base.ann[m]]
if __name__=='__main__':
 with Pool(5) as pool:results=pool.map(diagnostic,[(m,k) for m in range(1,13) for k in tags[1:]])
 z=pd.DataFrame(results,columns='month tag ann gain'.split());z.to_csv('rankboundary_gap.csv',index=False)
 print(z.groupby('tag').gain.agg(['mean','last',lambda x:sum(x>0)]))
