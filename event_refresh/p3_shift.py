from frequency import *
@functools.lru_cache(None)
def shifted(i,offset):
 j=np.searchsorted(ends,i);o=ranks(i)[0];h=o[:6].copy()
 ds=ends[j-3:j]+offset;assert max(ds)<i
 z=np.array([daily_rank(t)[h] for t in ds])
 ok=(z<32767).all(0);rep=(z<=6).any(0)
 h[ok]=h[ok][np.argsort(-rep[ok].astype(int),kind='stable')]
 b=baskets(np.r_[h,o[6:]])
 if offset==0:assert b==neutral(i)
 return b
def trial2(off):
 switch(lambda i:shifted(i,off));r=[];a={}
 for m in range(12,0,-1):
  v,t,*_=compare(0,m)
  r.append([off,m,*stats(v),t/20])
  a[str(off)+'-'+str(m)]=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
 print(off,r[0][2],np.mean([x[2] for x in r]),flush=True)
 return r,a
if __name__=='__main__':
 with Pool(4) as w:save(w.map(trial2,[-10,-5,-2,-1,0,1,2,5,10]),'p3_shift')
