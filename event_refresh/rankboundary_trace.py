from rankboundary import *
import rankboundary as rb
old=rb.swap
def one(i):
 rb.swap=lambda j,t:old(j,t) if i==j else None
 rb.rankq.cache_clear()
 run=setup(('', '4-10-1','21_40',0,1,0,''),12)
 return run()[0]
if __name__=='__main__':
 base=one(None);rows=[]
 for i in ends[(d[ends].month==12)&(d[ends].year>=2005)&(ends<end)]:
  if not old(i,'4-10-1'):continue
  v=one(i);gap=v/base-1
  idx=np.flatnonzero(abs(gap)>1e-9)
  rows.append([str(d[i].date()),str(d[start+idx[0]].date()) if len(idx) else '',100*gap[-1],100*gap.min(),100*gap.max()])
 t=pd.DataFrame(rows,columns='date first final low high'.split())
 z=pd.read_csv('rankboundary_pairs.csv').query("tag=='4-10-1'").merge(t)
 print(z[['date','removed','added','diff','gap','changedAB','first','final']].round(4).to_string(index=False))
 z.to_csv('rankboundary_trace.csv',index=False)
 print('clean',z[~z.gap]['diff'].describe())
