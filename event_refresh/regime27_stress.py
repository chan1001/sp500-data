from regime27 import *
def test(m):
 rows=[];events=[]
 for gold in [True,False]:
  run=setup(('', 'N','21_40',0,1,0,''),m)
  dv.stage='full';base=run(gold=gold)[0]
  dv.stage='long';v=run(gold=gold)[0]
  delta=np.log(v/base);g=[]
  for i in entries:
   if waits[i]<60:continue
   j=min([t for t in off if t>i]+[end-1]);b=min(j,ends[ends.searchsorted(i)+1])
   ix=slice(i-start,j+2-start)
   val=delta[j+1-start]-delta[i-start]
   g.append(val)
   events.append([m,gold,d[i].date(),waits[i],100*(v[b+1-start]/v[i-start]-base[b+1-start]/base[i-start]),100*np.expm1(val),100*(min(v[ix]/np.maximum.accumulate(v[ix]))-min(base[ix]/np.maximum.accumulate(base[ix])))])
  assert abs(sum(g)-delta[-1])<1e-7
  def gain(log):return 100*base[-1]**.05*np.expm1(log/20)
  rows.append([m,gold,*met(base)[:2],*met(v)[:2],gain(sum(g)),gain(sum(g)-max(g)),gain(sum(g)-sum(sorted(g)[-2:])),gain(sum(g[:3]+g[5:]))])
 return rows,events
if __name__=='__main__':
 with Pool(4) as pool:res=pool.map(test,range(1,13))
 q=pd.DataFrame(sum([a for a,b in res],[]),columns='m gold base dd staged sdd diff ex1 ex2 ex6163'.split())
 t=pd.DataFrame(sum([b for a,b in res],[]),columns='m gold signal wait first relative ddGain'.split())
 print(q.tail(2).round(3));print(q.groupby('gold').mean().round(3));print(t[t.m==12].round(3).to_string(index=False))
 print(t[t.gold].groupby('signal').relative.agg(['mean',lambda x:sum(x>0)]))
 q.to_csv('regime27_stress.csv',index=False);t.to_csv('regime27_six.csv',index=False)
