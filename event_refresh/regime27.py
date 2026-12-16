from convergence import *
from rankboundary import episodes
flags0=special('hold')
entries=[i for i in range(start+1,end) if flags0[i][0] and not flags0[i-1][0]]
off=[i for i in range(start+1,end) if not flags0[i][0] and flags0[i-1][0]]
assert off[0]<entries[0] and all(month[i] for i in entries)
waits={i:i-max(t for t in off if t<i) for i in entries}
dv.waits=waits
exec(dv.src.replace('  full=ann','''  if enter and i>first:
   until=next(j for j in range(i+1,end+1) if month[j])
   staged=stage=='half' or (stage=='long' and waits[i]>=60)
  if i==first:staged=False
  if staged and i<until:tgt={k:z*.5 for k,z in tgt.items()}
  full=ann'''),dv.__dict__)
code=Path('convergence.py').read_text().split('def setup')[1].split('def trial')[0]
exec('def setup'+code.replace('  old=ordered','  if refresh==2:return choose(tag,i)\n  old=ordered').replace('dv.drift,refresh,m','dv.drift,int(bool(refresh)),m'))
def trial2(job):
 m,r,stage=job
 dv.stage=stage;run=setup(('', 'N','21_40',0,r,0,''),m)
 x,t,n,ev,miss,_=run()
 yr=pd.Series(x,index=d[start:]).resample('YE').last().pct_change().dropna()
 row=[m,r,stage,*met(x),*episodes(x),n,t/20,met(run(fee=.003)[0])[0],','.join(sorted(miss))]
 vals=[]
 for i in entries:
  j=min([a for a in off if a>i]+[end-1])
  b=min(j,ends[ends.searchsorted(i)+1])
  a=i+1-start
  c=min([j]+[l for l in ends if i<l<end and d[l].month==m])
  vals.append([m,r,stage,d[i].date(),waits[i],j-i,100*(x[b+1-start]/x[a-1]-1),100*(x[c+1-start]/x[a-1]-1),100*(x[j+1-start]/x[a-1]-1)])
 return row,vals,yr
if __name__=='__main__':
 jobs=[(m,r,h) for m in range(12,0,-1) for r in range(3) for h in ['full','half','long']]
 with Pool(5) as pool:res=pool.map(trial2,jobs)
 z=pd.DataFrame([a for a,b,c in res],columns='m r stage ann dd early late deep split resets turn high missing'.split())
 assert z.ann.iloc[[0,3]].tolist()==[25.66,26.43]
 z.to_csv('regime27.csv',index=False)
 pd.DataFrame(sum([b for a,b,c in res],[]),columns='m r stage signal defense days first cycle whole'.split()).to_csv('regime27_events.csv',index=False)
 print(z.head(9).to_string(index=False))
 print('entries',len(entries),waits)
