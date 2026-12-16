import numpy as np,pandas as pd
from collections import Counter
from functools import lru_cache
from sectors import extra
z=np.load('panel.npz');dates=pd.DatetimeIndex(z['d']);P=z['p'];ticks=list(z['n']);ix={s:i for i,s in enumerate(ticks)}
sec={r.Symbol.replace('.','-'):r[2] for r in pd.read_csv('sectors.csv').itertuples(index=False)}
for label,syms in extra.items():
 for k in syms.split():sec.setdefault(k,label)
member=pd.read_csv('members.csv',parse_dates=['start','end'])
def rate(file,D):return pd.read_csv(file,index_col=0,parse_dates=True).iloc[:,0].dropna().reindex(D,method='ffill').to_numpy()
def simulate(name,D=dates,A=P,G=z['g'],static=False,strict=False,merger=None):
 S=A[:,ix['SPY']];w=pd.Series(S);ma=w.rolling(200).mean().values;fast=w.rolling(50).mean().values
 me=np.where(D.month[:-1]!=D.month[1:])[0];Y=rate('rates.csv',D);C=rate('cash.csv',D)
 @lru_cache(None)
 def rank(t):
  day=D[t];dt=min(day,pd.Timestamp('2025-12-31')) if static else day
  pool=member.loc[(member.start<=dt)&(member.end.isna()|(member.end>dt)),'ticker']
  j=me[me.searchsorted(t)-12]
  valid=np.isfinite(A[t-149:t+1]).all(0)&np.isfinite(A[j])
  keys=sorted(ix[k] for k in pool if k in ix and valid[ix[k]])
  return sorted(set(keys),key=lambda k:-A[t,k]/A[j,k])
 def order(t,li):
  ls=li.copy();j=me.searchsorted(t);hist=[rank(b) for b in me[j-3:j]]
  eligible=[k for k in li[:6] if all(k in h for h in hist)]
  chosen=sorted(eligible,key=lambda k:not any(k in h[:6] for h in hist))
  for k,v in zip(eligible,chosen):ls[li.index(k)]=v
  return ls
 def rsi(t,k):
  prices=A[:t+1,k];bad=np.where(~np.isfinite(prices))[0];x=np.diff(prices[bad[-1]+1:] if len(bad) else prices)
  if len(x)<15:return 101
  a=np.maximum(x,0);b=abs(x);gain=a[:14].mean();total=b[:14].mean()
  for i in range(14,len(x)):gain=(13*gain+a[i])/14;total=(13*total+b[i])/14
  return 100*gain/total if total else 50
 cash=1.;gold=0.;hold={};prev={};on=lock=False;down=up=last=0;start=D.get_loc('2005-12-30');nav=[1.];events=[];staged=False
 for t in range(D.searchsorted('2000-01-01'),len(D)-1):
  close=D[t].month!=D[t+1].month;was=on
  up=up+1 if S[t]>ma[t] else 0;down=down+1 if S[t]<.97*ma[t] else 0
  if close:on=bool(up)
  elif name=='NVRED' and t-last>=60 and up>=3:on=True
  if down>=3:on=False
  if was and not on:last=t
  enter=on and not was
  lock=on and (enter or lock) and fast[t]<=ma[t]
  if t<start:continue
  annual=close and D[t].month==12
  if close:staged=False
  if enter and name=='long' and t-last>=60:staged=True
  if annual:
   annual_list=rank(t) if name=='base' else order(t,rank(t))
   current=annual_list
  elif enter and name!='base':current=order(t,annual_list)
  if close or (enter and name!='base'):
   industry={}
   for k in current:
    industry.setdefault(sec.get(ticks[k],ticks[k]),k)
    if len(industry)==3:break
   baskets=[]
   for raw in [current[:3]+list(industry.values()),current[:6]]:
    mult=Counter(raw);ids=[k for k in mult if np.isfinite(A[t-149:t+1,k]).all()]
    a=A[t-21:t+1,ids];r=(a[1:]/a[:-1]-1)@np.array([mult[k]/6 for k in ids])
    scale=.5 if r.std(ddof=1)*np.sqrt(252)>(.45 if name=='base' else .40) else 1
    baskets.append({k:mult[k]/6*scale*(.5 if A[t,k]<A[t-149:t+1,k].mean() else 1) for k in ids})
  target={k:v*(.5 if staged else 1) for k,v in baskets[int(lock)].items() if k in prev or rsi(t,k)<=70} if on else {}
  drift=name=='NVRED' and close and any(hold.get(k,0)/nav[-1]>v+.05 for k,v in target.items())
  full=annual or prev!=target or drift
  cash*=1+C[t]/100*(D[t+1]-D[t]).days/360
  gold*=G[t+1]/G[t]
  for k in list(hold):
   if np.isfinite(A[t+1,k]):hold[k]*=A[t+1,k]/A[t,k]
   else:cash+=hold.pop(k)*(merger or {}).get(ticks[k],1)
  value=cash+gold+sum(hold.values())
  if full or close:
   net=value
   for _ in range(9):
    equity={k:net*v for k,v in target.items()} if full else hold
    metal=(net-sum(equity.values()))*(.8 if Y[t-2]<Y[t-65] else .5)
    net=value-.001*(abs(metal-gold)+sum(abs(hold.get(k,0)-equity.get(k,0)) for k in hold.keys()|equity.keys()))
   hold=equity;gold=metal;cash=net-gold-sum(hold.values());value=net
   events.append([name,D[t],D[t+1],on,lock,enter,drift,full,sum(target.values()),','.join(ticks[k] for k in target)])
  prev=target;nav.append(value)
 return pd.Series(nav,index=D[start:]),events
if __name__=='__main__':
 from final27 import run27,models
 for name in models:
  x,e=simulate(name);v=run27(name);err=abs(x/v-1);print(name,x.iloc[-1]**.05-1,err.max(),err[err>1e-9].head(1),flush=True)
