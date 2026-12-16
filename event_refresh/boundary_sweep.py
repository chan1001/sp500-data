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
 for m in (range(12,0,-1) if True else [12]):
  v,t,*_=compare(0,m)
  if rule==.45 and m==12 and style=='normal':assert abs(v-np.load('paths.npz')[tag+'M3']).max()<1e-9
  y=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
  rows.append([tag,style,rule,m,100*(v[d.get_loc('2021-12-20')-start]/v[d.get_loc('2021-11-19')-start]-1),*stats(v),100*((1+y[y.index.year!=2021]).prod()**(1/19)-1),t/20,100*(min(v[a21-start:b21-start+1])/v[a21-start]-1)])
 return rows
if __name__=='__main__':
 specs=[(t,f,r) for t in ['N','base'] for f in ['normal'] for r in [.38,.39,.4,.41,.42,.43,.44,.45,.46,'smooth','target']]
 with Pool(6) as w:res=w.map(run_boundary,specs,chunksize=1)
 z=pd.DataFrame(sum(res,[]),columns='tag style rule anchor dec21 CAGR MDD early late ex2 worst worst5 ex21 turn drop21'.split())
 z.round(5).to_csv('boundary_sweep.csv',index=False)
 print(z[(z.tag=='N')&(z.anchor==12)].round(2).to_string(index=False))
