from internal_cap import *
def run_boundary(spec):
 tag,style,rule=spec
 fn=neutral if tag=='N' else basepick
 choose=fn if style=='normal' else design(tag,'equal')
 ref=fn if rule=='normalGate' else design(tag,'equal') if rule=='equalGate' else choose
 switch(choose)
 @functools.lru_cache(None)
 def risk(i,sel,m):
  w=ref(sel)[m]
  good=[k for k in w if np.isfinite(p[i-149:i+1,k]).all()]
  if not good:return {}
  h=p[i-21:i+1,good]
  vol=np.std((h[1:]/h[:-1]-1)@(np.array([w[k] for k in good])/6),ddof=1)*np.sqrt(252)
  if rule=='smooth':mult=np.clip(1-(vol-.40)*5,.5,1)
  elif rule=='target':mult=np.clip(.35/max(1e-10,vol),.5,1)
  else:mult=.5 if vol>(rule if type(rule)==float else .45) else 1
  return {k:v/6*mult*(.5 if p[i,k]<np.mean(p[i-149:i+1,k]) else 1) for k,v in choose(sel)[m].items() if np.isfinite(p[i-149:i+1,k]).all()}
 q.overlay=risk
 rows=[]
 for m in ([12]):
  v,t,*_=compare(0,m)
  if rule==.45 and m==12 and style=='normal':assert abs(v-np.load('paths.npz')[tag+'M3']).max()<1e-9
  high=low=0;ev=[]
  for j in range(1,len(v)+1):
   if j==len(v) or v[j]>=v[high]:
    if v[low]/v[high]<=.85:
     sp=s[start+high:start+low+1]
     ev.append([tag,rule,str(d[start+high].date()),str(d[start+low].date()),100*(1-v[low]/v[high]),100*(1-min(sp/np.maximum.accumulate(sp)))])
    high=low=j
   elif v[j]<v[low]:low=j
  return ev
if __name__=='__main__':
 specs=[(t,f,r) for t in ['N','base'] for f in ['normal'] for r in [.38,.39,.4,.41,.42,.43,.44,.45,.46,'smooth','target']]
 with Pool(6) as w:res=w.map(run_boundary,specs,chunksize=1)
 z=pd.DataFrame(sum(res,[]),columns='tag rule peak trough drawdown spyDD'.split())
 z.to_csv('boundary_events.csv',index=False)
 for (tag,k),v in z.groupby(['tag','rule']):print(tag,k,len(v),sum(v.drawdown>=20),sum((v.drawdown>=20)&(v.spyDD<=5)),sum(v.spyDD<=5))
