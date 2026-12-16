from reentry import *
def arm(tag,policy,m):
 dates=ends[d.month[ends]==m]
 @functools.lru_cache(None)
 def fn(i):
  a=dates[np.searchsorted(dates,i,side='right')-1]
  if a==i:return annual(a,tag)
  raw=ranks(a)[0];old=ordered(a,raw,tag)
  if policy=='keep':return baskets(old)
  updated=ordered(i,old if policy!='reset' else raw,tag)
  if policy=='B':
   return [dict(parts(old)[0]+parts(updated)[1]),basepick(a)[1]]
  if policy=='A':
   return [dict(parts(updated)[0]+parts(old)[1]),basepick(a)[1]]
  if policy=='inc':
   updated=ordered(i,old,'M_6_1')
   ok,rep=history(i)
   recent=series(i,'M')[:,old[:6]]
   valid=(recent<32767).all(0)
   hits=(recent<=6).any(0)&(ranks(i)[1][old[:6]]<=6)
   h=old[:6].copy();h[valid]=h[valid][np.argsort(-hits[valid].astype(int),kind='stable')]
   updated=np.r_[h,old[6:]]
  return baskets(updated)
 switch(fn);return fn
def run_arm(spec):
 tag,pol=spec;key=tag+'_'+pol;rows=[];annualret={}
 for m in range(12,0,-1):
  fn=arm(tag,pol,m)
  v,t,_,ev,*_=compare(int(pol!='keep'),m)
  rows.append([key,m,*stats(v),t/20])
  annualret[key+'-'+str(m)]=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
  if m==12 and pol=='priority':
   print(key,'stress',*[met(compare(1,12,**kw)[0]) for kw in [{'fee':.003},{'gold':False}]],flush=True)
   for i,_ in ev:
    a=ends[(ends<=i)&(d.month[ends]==12)][-1]
    x,y=Counter(fn(a)[0]),Counter(fn(i)[0])
    if x!=y:print(key,d[i].date(),[names[k] for k in (x-y).elements()],[names[k] for k in (y-x).elements()],flush=True)
 print(key,rows[0][2],np.mean([x[2] for x in rows]),flush=True)
 return rows,annualret
if __name__=='__main__':
 jobs=[('M_6_1',p) for p in ['keep','priority','reset','A','B','inc']]+[(k,p) for k in ['W_6_6','D_6_30','M_6_2'] for p in ['priority','keep']]
 with Pool(6) as w:save(w.map(run_arm,jobs),'refresh_audit')
