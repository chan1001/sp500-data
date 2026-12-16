from life_eligible import *
from life_check import pickcheck
from multiprocessing import Pool
@functools.lru_cache(None)
def signals(i):
 j=np.searchsorted(ends,i);o=ranks(i)[0];h=o[:6];ok,rep=history(i)
 prev=ranks(ends[j-1])[1][h]
 # Top 6 if numerator updates but denominator stays at last month's vintage (13m)
 def counter(t,a):
  r=p[t,o]/p[a,o]
  return np.isin(h,o[np.argsort(-np.nan_to_num(r,nan=-1),kind='stable')[:6]])
 price=counter(i,ends[j-13]);roll=counter(ends[j-1],ends[j-12])
 return dict(base=np.ones(6,bool),p3=rep,neutral=rep,speed=prev<=20,price=price,roll=roll,
             confirm=rep|price,both=rep&price,slow=rep|(prev<=20))
@functools.lru_cache(None)
def choose_p3(tag,i):
 o=ranks(i)[0];h=o[:6].copy();ok,rep=history(i)
 if tag=='p3':ok=np.ones(6,bool)
 score=signals(i)[tag]
 h[ok]=h[ok][np.argsort(-score[ok].astype(int),kind='stable')]
 b=baskets(np.r_[h,o[6:]])
 if tag=='neutral':assert b==neutral(i)
 if tag=='p3':assert b==pickcheck('three',i)
 if tag=='base':assert b==basepick(i)
 return b
orig=q.rsi
def task(spec):
 tag,policy=spec;switch(functools.partial(choose_p3,tag));rows=[];years={}
 for m in range(12,0,-1):
  anchor=ends[d.month[ends]==m]
  @functools.lru_cache(None)
  def rep_set(sel):
   ok,rep=history(sel)
   return set(ranks(sel)[0][:6][ok&rep])
  def gate(i,k):
   v=orig(i,k)
   if v is None:return None
   if policy=='none':return 50
   eligible=k in rep_set(anchor[np.searchsorted(anchor,i,side='right')-1])
   limit={'easy':(75,70),'strict':(70,65),'split':(75,65),'skiprepeat':(100,70)}[policy][int(not eligible)]
   return 71 if v>limit else 50
  q.rsi=orig if policy=='normal' else gate
  v,turn,*_=compare(0,m)
  if m==12 and policy=='normal' and tag in ['base','p3','neutral']:assert met(v)[0]=={'base':23.05,'p3':25.43,'neutral':24.65}[tag]
  years[tag+'_'+policy+'_'+str(m)]=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
  rows.append([tag,policy,m,*stats(v),turn/20])
 print(tag,policy,np.round(rows[0][3:10],2),round(np.mean([r[3] for r in rows]),2),flush=True)
 q.rsi=orig
 return rows,years
if __name__=='__main__':
 specs=[(k,'normal') for k in ['base','p3','neutral','speed','price','roll','confirm','both','slow']]+[(k,h) for k in ['base','neutral'] for h in ['none','skiprepeat','easy','strict','split']]
 with Pool(6) as w:res=w.map(task,specs)
 pd.DataFrame(sum([r for r,y in res],[]),columns='tag policy month CAGR MDD early late ex2 worst worst5 turn'.split()).round(5).to_csv('p3_strategy.csv',index=False)
 pd.DataFrame({k:v for _,y in res for k,v in y.items()}).to_csv('p3_annual.csv')
