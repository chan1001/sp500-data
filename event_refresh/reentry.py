from frequency import *
def setup(anchor,tag,rule):
 dates=ends[d.month[ends]==anchor]
 @functools.lru_cache(None)
 def pick_event(i):
  a=dates[np.searchsorted(dates,i,side='right')-1]
  if a==i or rule=='keep':return annual(a,tag)
  assert month[i]
  old=ordered(a,ranks(a)[0],tag);o,rank=ranks(i);fresh=ordered(i,o,tag)
  A,B=parts(old);C,D=parts(fresh)
  if rule=='refresh':return baskets(fresh)
  if rule=='B':return [dict(A+D),basepick(a)[1]]
  if rule=='A':return [dict(C+B),basepick(a)[1]]
  if rule=='lock':return [dict(A+B),basepick(i)[1]]
  if rule=='rank':
   head=old[:6][np.argsort(rank[old[:6]],kind='stable')]
   return baskets(np.r_[head,old[6:]])
  if rule=='priority':return baskets(ordered(i,old,tag))
  if rule=='half':
   return [{k:v/2 for k,v in (Counter(x)+Counter(y)).items()} for x,y in zip(baskets(old),baskets(fresh))]
  if rule in ['weak','rank50','weak50','vacant']:
   keep=[]
   for k in old[:6]:
    hist=p[i-149:i+1,k]
    weak=not np.isfinite(hist).all() or hist[-1]<hist.mean()
    low=rank[k]>50
    if k in o and not dict(weak=weak,rank50=low,weak50=weak and low,vacant=False)[rule]:keep.append(k)
   return baskets(keep+[k for k in fresh if k not in keep])
  raise ValueError(rule)
 switch(pick_event)
def trial(spec):
 tag,rule=spec;key=tag+'_'+rule
 rows=[];yrs={}
 for m in range(12,0,-1):
  setup(m,tag,rule)
  v,t,_,ev,*_=compare(int(rule!='keep'),m)
  if m==12 and key in ['base_keep','base_refresh','M_6_1_keep']:
   assert met(v)[0]=={'base_keep':23.05,'base_refresh':18.78,'M_6_1_keep':24.65}[key]
  rows.append([key,m,*stats(v),t/20])
  yrs[key+'-'+str(m)]=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
 print(key,np.round(rows[0][2:9],2),round(np.mean([r[2] for r in rows]),2),flush=True)
 return rows,yrs
if __name__=='__main__':
 specs=[(t,r) for t in ['base','M_6_1'] for r in 'keep refresh B A lock rank priority half weak rank50 weak50 vacant'.split() if (t,r)!=('base','priority')]
 with Pool(5) as w:save(w.map(trial,specs),'reentry')
