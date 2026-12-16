from bridge26 import *
import inspect
D,A,G=panel()
book={}
exec(inspect.getsource(simulate).replace('def simulate','def trace').replace('prev=target;nav.append(value)','book[t+1]=(hold.copy(),gold,cash);prev=target;nav.append(value)'))
x,e=trace('NVRED',D,A,G,False,merger={'WBD':31.01666668/30.95})
a=D.get_loc('2026-06-22');b=D.get_loc('2026-11-20')
rate0=rate("cash.csv",D)
peak=x.loc[D[a]];res=Counter()
for t in range(a,b):
 stocks,gold,bank=book[t]
 for k,v in stocks.items():
  res[ticks[k]]+=v*((A[t+1,k]/A[t,k] if np.isfinite(A[t+1,k]) else 31.01666668/30.95)-1)
 res['GLD']+=gold*(G[t+1]/G[t]-1)
 res['cash']+=bank*rate0[t]/100*(D[t+1]-D[t]).days/360
res['cost']=x.loc[D[b]]-peak-sum(res.values())
print({str(k):round(v/peak*100,4) for k,v in res.items()})
print('peak', {str(ticks[k]):round(v/peak*100,4) for k,v in book[a][0].items()})
print('WBD at 10-05',book[D.get_loc('2026-10-05')][0].get(ix['WBD'],0))
pd.Series(res).mul(100/peak).to_csv('attribution26.csv')
