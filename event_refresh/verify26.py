from bridge26 import *
D,A,G=panel()
for name in ['base','NVRED']:
 x,e=simulate(name,D,A,G,False,merger={'WBD':31.01666668/30.95})
 v=x.loc['2025-12-31':];k=(v/v.cummax()).idxmin();j=v.loc[:k].idxmax()
 i=D.get_loc(j);l=D.get_loc(k)
 print(name,j,k,100*(v[j]/v.iloc[0]-1),100*(v[k]/v.iloc[0]-1),100*(A[l,ix['SPY']]/A[i,ix['SPY']]-1))
 for n in ['WDC','STX','MU','SPY','NEM']:print(n,100*(A[l,ix[n]]/A[i,ix[n]]-1))
print('universe coverage')
for date in ['2026-01-30','2026-02-27','2026-03-31']:
 i=D.get_loc(date);h=member[(member.start<=D[i])&(member.end.isna()|(member.end>D[i]))]
 prior=np.where(D.month[:-1]!=D.month[1:])[0];t=prior[prior.searchsorted(i)-12]
 a=[ix[k] for k in h.ticker if k in ix and np.isfinite(A[i-149:i+1,ix[k]]).all() and np.isfinite(A[t,ix[k]])]
 print('unresolved',set(h.ticker)-{ticks[k] for k in a})
 print(date,len(h),len(a),[(ticks[k],round(A[i,k]/A[t,k],2)) for k in sorted(a,key=lambda k:-A[i,k]/A[t,k])[:9]])
for n in ['SPY','WDC','STX','MU']:
 h=A[i:l+1,ix[n]]
 print(n,"peak to trough price",100*(A[l,ix[n]]/A[D.get_loc('2026-06-22'),ix[n]]-1))
v=A[D.get_loc('2026-06-22'):l+1,ix['SPY']];print("spy DD",100*min(v/np.maximum.accumulate(v)-1))
