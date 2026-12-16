from frequency import *
@functools.lru_cache(None)
def choose(tag,i):
 if tag=='base':return basepick(i)
 if tag=='N':return neutral(i)
 if tag=='D':return annual(i,'D_6_30')
 o=ranks(i)[0]
 return [dict(parts(o)[0]+parts(ordered(i,o,'M_6_1'))[1]),basepick(i)[1]]
@functools.lru_cache(None)
def obs(tag,i,sel,mode):
 w=choose(tag,sel)[mode];ids=[k for k in w if np.isfinite(p[i-149:i+1,k]).all()]
 h=p[i-149:i+1,ids];x=(h[1:]/h[:-1]-1)@(np.array([w[k] for k in ids])/6)
 weights={k:w[k]/6*(.5 if h[-1,j]<h[:,j].mean() else 1) for j,k in enumerate(ids)}
 vols=[float(np.std(arr,ddof=1)*np.sqrt(252)) for arr in [x[-10:],x[-21:],x[-42:],x[-63:],x[-42:-21]]]
 return weights,vols
def scale(rule,v):
 a,b,c,h,prev=v
 if rule=='ramp':return min(1,max(.5,1-5*(b-.40)))
 if rule=='target':return min(1,max(.5,.35/max(b,1e-8)))
 if rule=='rise':hit=b>.45 or (b>.35 and b>prev*1.5)
 elif rule=='burst':hit=b>.45 or (a>.45 and a>1.5*h)
 elif rule=='two':hit=sum(z>.4 for z in [a,b,h])>=2
 elif rule=='mix':hit=.5*(b+h)>.40
 elif rule=='fast':hit=.5*(a+b)>.40
 elif rule=='steps':return .5 if b>.45 else .75 if b>.35 else 1.
 else:
  n,t=map(int,rule.split('_'));hit={10:a,21:b,42:c,63:h}[n]>t/100
 return .5 if hit else 1.
def install(tag,rule):
 fn=functools.partial(choose,tag);q.pick=core.pick=fn
 @functools.lru_cache(None)
 def risk(i,sel,mode):
  w,v=obs(tag,i,sel,mode)
  f=scale('21_40' if rule in ['stepback','band'] else rule,v)
  if rule in ['stepback','band'] and f==1 and i>sel:
   last=ends[np.searchsorted(ends,i)-1]
   if rule=='stepback':f=min(1,risk(last,sel,mode)[1]+.25)
   elif v[1]>=.35:f=risk(last,sel,mode)[1]
  return {k:z*f for k,z in w.items()},f
 q.overlay=lambda i,sel,mode:risk(i,sel,mode)[0]
def results(tag,m,rule,kw={}):
 install(tag,rule)
 v,t,tr,*_=compare(0,m,**kw)
 if rule=='21_45' and m==12 and not kw:
  assert met(v)[0]=={'N':24.65,'base':23.05,'D':24.39,'B':24.28}[tag]
  if tag in ('N','base'):assert np.max(abs(v-np.load('paths.npz')[tag+'M3']))<1e-9
 yr=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
 ex=100*((1+yr[yr.index.year!=2021]).prod()**(1/19)-1)
 hi=low=cuts=div=0
 for j in range(1,len(v)+1):
  if j==len(v) or v[j]>=v[hi]:
   if v[low]/v[hi]<=.80:
    cuts+=1;sp=s[start+hi:start+low+1];div+=int(min(sp/np.maximum.accumulate(sp))>=.95)
   hi=low=j
  elif v[j]<v[low]:low=j
 return [tag,m,rule,*stats(v),ex,t/20,tr,cuts,div],yr
rules='21_45 21_40 10_45 10_40 42_45 42_40 63_45 63_40 fast mix two rise burst ramp target steps stepback band'.split()
cols='tag anchor rule CAGR MDD early late ex2 worst worst5 ex21 turn resets dd20 divergence'.split()
def job(spec):
 tag,m=spec
 r=[results(tag,m,k) for k in rules]
 print(tag,m,flush=True)
 return [a for a,b in r],{tag+'-'+str(m)+'-'+a[2]:b for a,b in r}
if __name__=='__main__':
 with Pool(6) as w:
  rows=[];ys={}
  for r,z in w.imap(job,[(k,m) for m in range(12,0,-1) for k in ['N','base','D','B']]):
   rows+=r;ys.update(z)
   if len(rows)%(len(rules)*4)==0:pd.DataFrame(rows,columns=cols).round(5).to_csv('vol_study.csv',index=False)
 pd.DataFrame(ys).to_csv('vol_years.csv')
