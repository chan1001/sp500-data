from life_eligible import *
from multiprocessing import Pool
week=d.to_period('W-FRI')
weeks=np.flatnonzero(np.r_[week[:-1]!=week[1:],True])
@functools.lru_cache(None)
def daily_rank(i):
 k=d.searchsorted(d[i]-pd.DateOffset(years=1),side='right')-1
 if month[i]:k=ends[np.searchsorted(ends,i)-12]
 eligible=np.flatnonzero(u[i]&np.isfinite(p[k])&np.isfinite(p[i-149:i+1]).all(axis=0))
 order=eligible[np.argsort(-p[i,eligible]/p[k,eligible],kind='stable')]
 x=np.full(len(names),32767,np.int16);x[order]=np.arange(1,len(order)+1)
 if month[i]:assert np.array_equal(order,ranks(i)[0])
 return x
@functools.lru_cache(None)
def series(i,grid):
 j=np.searchsorted(ends,i);w=np.searchsorted(weeks,i)
 a={'D':np.arange(i-63,i),'W':weeks[w-13:w],'M':ends[j-3:j],'Y':ends[j-12:j]}[grid]
 return np.stack([daily_rank(t) for t in a])
def ordered(i,o,tag):
 if tag=='base':return o
 grid,limit,minimum=tag.split('_')
 scores=series(i,grid)[:,o[:6]]
 valid=(scores<32767).all(0)
 above=scores<=int(limit)
 if minimum.startswith('s'):
  n=int(minimum[1:]);rep=np.any(np.lib.stride_tricks.sliding_window_view(above,n,axis=0).all(-1),axis=0)
 else:rep=above.sum(0)>=int(minimum)
 h=o[:6].copy();h[valid]=h[valid][np.argsort(-rep[valid].astype(int),kind='stable')]
 return np.r_[h,o[6:]]
def parts(o):
 a=Counter(o[:3]);return a,Counter(baskets(o)[0])-a
@functools.lru_cache(None)
def annual(i,tag):
 o=ranks(i)[0];b=baskets(ordered(i,o,tag))
 if tag=='M_6_1':assert b==neutral(i)
 return b
def one(tag):
 switch(functools.partial(bytag,tag))
 values=[];yrs={}
 for m in range(12,0,-1):
  v,t,*_=compare(0,m)
  if m==12 and tag in ['base','M_6_1']:assert met(v)[0]==(23.05 if tag=='base' else 24.65)
  yrs[tag+'-'+str(m)]=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
  values.append([tag,m,*stats(v),t/20])
 print(tag,np.round(values[0][2:9],2),round(np.mean([r[2] for r in values]),2),flush=True)
 return values,yrs
def bytag(tag,i):return annual(i,tag)
def save(res,prefix):
 f=pd.DataFrame(sum([r for r,y in res],[]),columns='tag month CAGR MDD early late ex2 worst worst5 turn'.split())
 f.round(5).to_csv(prefix+'.csv',index=False)
 pd.DataFrame({k:v for r,y in res for k,v in y.items()}).to_csv(prefix+'_yrs.csv')
def warm():
 for i in range(d.searchsorted('2004-01-01'),end):daily_rank(i)
if __name__=='__main__':
 warm()
 tags='base M_6_1 M_6_2 M_10_1 M_15_1 M_20_1 Y_6_2 W_6_1 W_6_3 W_6_6 W_6_s3 D_6_1 D_6_5 D_6_15 D_6_30 D_6_s5 D_6_s15 D_10_15 D_15_15 D_20_15'.split()
 with Pool(6) as w:save(w.map(one,tags),'frequency')
