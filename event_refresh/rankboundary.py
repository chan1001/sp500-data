from quarter import *
exec('def episodes'+Path('risk5.py').read_text().split('def episodes')[1].split('def calc')[0])
def mdd(v):return 100*(min(v/np.maximum.accumulate(v))-1)
tags=['N']+[f'{lo}-{n}-{h}' for lo in [6,4] for n in [8,10] for h in [2,1]]
@functools.lru_cache(None)
def swap(i,tag):
 if tag=='N':return None
 lo,n,h=map(int,tag.split('-'));o=ranks(i)[0];j=ends.searchsorted(i)
 z=np.stack([daily_rank(t)[o[:n]] for t in ends[j-3:j]])
 eligible=(z<32767).all(0);hits=(z<=6).sum(0)
 out=[k for k in range(5,lo-2,-1) if eligible[k] and hits[k]==0]
 inc=[k for k in range(6,n) if eligible[k] and hits[k]>=h]
 if inc and out:return out[0],inc[0]
@functools.lru_cache(None)
def rankq(i,tag):
 o=ranks(i)[0].copy();pair=swap(i,tag)
 if pair:
  a,b=pair;o[a],o[b]=o[b],o[a]
 return ordered(i,o,'M_6_1')
def selectq(tag,i):return baskets(rankq(i,tag))
exec('def setup'+code.replace('choose(tag,a)','selectq(tag,a)').replace("ordered(a,ranks(a)[0],'M_6_1')","rankq(a,tag)"))
def runb(job):
 m,k,r=job
 run=setup(('',k,'21_40',0,r,0,''),m)
 x,t,n,_,miss,_=run()
 yr=pd.Series(x,index=d[start:]).resample('YE').last().pct_change().dropna()
 return [m,k,r,*met(x),*episodes(x),t/20,n,met(run(fee=.003)[0])[0],' '.join(sorted(miss))],yr
def detail():
 rows=[]
 for i in ends[(d[ends].year>=1997)&(d[ends].year<=2024)]:
  j=ends.searchsorted(i);a=i+1;b=min(end,ends[j+12]+1)
  if ends[j+12]+1>end and d[i].month!=12:continue
  for tag in tags[1:]:
   pair=swap(i,tag)
   if not pair:continue
   out,inc=ranks(i)[0][list(pair)]
   def ret(k):
    h=p[a:b+1,k];n=np.isfinite(h).cumprod().sum()
    return (h[n-1]/h[0]-1 if n else 0),n<len(h)
   x,e=ret(out);y,f=ret(inc)
   rows.append([d[i].date(),d[i].month,tag,pair[0]+1,pair[1]+1,names[out],names[inc],x,y,y-x,e or f,selectq('N',i)[0]!=selectq(tag,i)[0]])
 pd.DataFrame(rows,columns='date month tag outRank inRank removed added old new diff gap changedAB'.split()).to_csv('rankboundary_pairs.csv',index=False)
if __name__=='__main__':
 detail()
 jobs=[(m,k,r) for m in range(12,0,-1) for k in tags for r in [0,1]]
 with Pool(6) as pool:res=pool.map(runb,jobs)
 z=pd.DataFrame([a for a,b in res],columns='month tag refresh ann dd early late deep split turn resets high missing'.split())
 assert z.ann.iloc[:2].tolist()==[25.66,26.43]
 z.to_csv('rankboundary.csv',index=False)
 pd.DataFrame({str(m)+'_'+k+'_'+str(r):v for (m,k,r),(_,v) in zip(jobs,res)}).to_csv('rankboundary_years.csv')
