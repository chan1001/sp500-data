from frequency import *
def trial3(k):
 rows=[];r={}
 for m in range(12,0,-1):
  dates=ends[d.month[ends]==m]
  @functools.lru_cache(None)
  def fn(i):
   a=dates[np.searchsorted(dates,i,side='right')-1]
   if a==i:return neutral(i)
   o=ordered(a,ranks(a)[0],'M_6_1');h=o[:6].copy()
   j=np.searchsorted(ends,i);ds=ends[j-3:j]+k;assert max(ds)<i
   z=np.array([daily_rank(t)[h] for t in ds]);ok=(z<32767).all(0);rep=(z<=6).any(0)
   h[ok]=h[ok][np.argsort(-rep[ok].astype(int),kind='stable')]
   return baskets(np.r_[h,o[6:]])
  switch(fn)
  v,t,*_=compare(1,m)
  rows.append([k,m,*stats(v),t/20]);r[str(k)+'-'+str(m)]=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
  if k==0 and m==12:
   switch(neutral);ref=compare(0,12)[0]
   cut=np.where(year & (d.year>=2005)&(d.year<2025))[0]+1-start
   cut=np.r_[cut,len(v)-1]
   diff=np.diff(np.log(v[cut]/ref[cut]))
   print('cycles',[(2006+j,round(x*100,3)) for j,x in enumerate(diff) if abs(x)>1e-7])
   print('omit2',np.expm1(np.delete(diff,np.argsort(-diff)[:2]).mean())*100)
 print(k,rows[0][2],np.mean([row[2] for row in rows]),flush=True)
 return rows,r
if __name__=='__main__':
 with Pool(6) as w:save(w.map(trial3,[-5,-2,-1,0,1,2,5]),'entry_shift')
