import numpy as np,pandas as pd,os,sys,math,functools,json
from collections import Counter
from pathlib import Path
sys.path.insert(0,'../isolated')
from signal_engine import market_step,basket_month_end
from admission import evaluate
z=np.load('panel.npz');d=pd.DatetimeIndex(z['d']);names=list(map(str,z['n']));idx={n:i for i,n in enumerate(names)};p=z['p'];s=p[:,idx['SPY']];g=z['g']
u=z['u'];m=pd.read_csv('members.csv')
for t,a,b in m[['ticker','start','end']].itertuples(index=False,name=None):
 if t in idx:u[d.searchsorted(pd.Timestamp(a)):len(d) if pd.isna(b) else d.searchsorted(pd.Timestamp(b)),idx[t]]=True
sect={}
if Path('sectors.csv').stat().st_size:
 c=pd.read_csv('sectors.csv')
 for t,sec in zip(c.Symbol,c['GICS Sector']):sect[t.replace('.','-')]=sect[t]=sec
from sectors import extra
for group,tickers in extra.items():
 for t in tickers.split():sect.setdefault(t,group)
def rates(f):
 r=pd.read_csv(f,index_col=0,parse_dates=True,na_values='.').iloc[:,0].dropna();return r.reindex(d,method='ffill').values
y=rates('rates.csv');cash=rates('cash.csv')
end=len(d)-1;start=d.searchsorted('2005-12-30')
print(d[start],d[-1],np.isnan(g[start:]).sum(),len(sect))
month=np.r_[d.month[:-1]!=d.month[1:],True];year=np.r_[d.year[:-1]!=d.year[1:],True]
spy=pd.Series(s);ma=spy.rolling(200).mean();short=spy.rolling(50).mean()
market=dict(market_on=False,lock_top6=False,under_97_streak=0);flags={}
for i in range(d.searchsorted('2000-01-01'),end):
 if i<200:continue
 market=market_step(market,float(s[i]),float(ma[i]),float(short[i]),bool(month[i]));flags[i]=market['market_on'],market['lock_top6']
@functools.lru_cache(None)
def pick(i):
 j=d.searchsorted(d[i]-pd.DateOffset(years=1),side='right')-1
 # last trading session of corresponding prior month if T is month-end
 if month[i]:j=d.searchsorted((d[i]-pd.DateOffset(years=1))+pd.offsets.MonthEnd(0),side='right')-1
 ok=np.flatnonzero(u[i]&np.isfinite(p[j])&np.isfinite(p[i])&np.isfinite(p[i-149:i+1]).all(axis=0))
 rank=ok[np.argsort(-p[i,ok]/p[j,ok],kind='stable')]
 a=list(rank[:3]);b=[];seen=set()
 for k in rank:
  group=sect.get(names[k],names[k])
  if group not in seen:b.append(k);seen.add(group)
  if len(b)==3:break
 return [dict(Counter(a+b)),dict(Counter(rank[:6]))]
@functools.lru_cache(None)
def overlay(i,sel,mode):
 base={k:v/6 for k,v in pick(sel)[mode].items()}
 h={k:p[i-149:i+1,k] for k in base}
 if not all(np.isfinite(v).all() for v in h.values()):
  h={k:v for k,v in h.items() if np.isfinite(v).all()};base={k:v for k,v in base.items() if k in h}
 if not base:return {}
 b=basket_month_end({str(k):list(map(float,v)) for k,v in h.items()},{str(k):v for k,v in base.items()},{})
 return {k:v*b['vol_factor']*b['stock_state'][str(k)] for k,v in base.items()}
@functools.lru_cache(None)
def rsi(i,k):
 v=p[:i+1,k];bad=np.flatnonzero(~np.isfinite(v));v=v[(bad[-1]+1 if len(bad) else 0):]
 if len(v)<16:return None
 x=np.diff(v);w=(13/14)**np.arange(len(x)-1,-1,-1)/14;w[:14]=(13/14)**(len(x)-14)/14
 total=w@abs(x)
 return 100*(w@x.clip(min=0))/total if total else 50
def run(rule,fee=.001,first=start,top=False,gold=True):
 old={};adm=frozenset();pos={};au=0.;bank=1.;nav=[1.];turn=0;events=[];trades=0;missing=set();unknown=set()
 on0=lo0=False
 for i in range(first,end):
  on,lo=flags[i];mode=int(top or lo)
  ann=year[i] or i==first
  enter=on and not on0
  flip=on and on0 and lo!=lo0 and not top
  def decide(j):
   wt=bases[j] if on else {}
   a=evaluate(frozenset(map(str,adm)),{str(k):v for k,v in wt.items()},{str(k):rsi(i,k) for k in wt if k not in adm},missing_policy='live_candidate')
   return {int(k):v for k,v in a.target.items() if v>0}
  if ann or month[i]:bases=[overlay(i,i if ann else sel,k) for k in range(2)]
  tgt=decide(mode)
  refresh=not ann and on and ((rule in (1,2,3,4) and enter) or (rule==5 and set(tgt)!=set(old) and bool(tgt)) or (rule in (2,3,4) and flip) or (rule==3 and tgt!=old) or (rule==4 and month[i]))
  if ann or refresh:
   sel=i;bases=[overlay(i,i,k) for k in range(2)]
   tgt=decide(mode)
   if refresh:events.append((i,','.join(names[k] for k in tgt)))
   if not top:unknown.update(names[k] for k in pick(i)[0] if names[k] not in sect)
  full=ann or tgt!=old
  adm=frozenset(tgt);old=tgt;on0=on;lo0=lo
  bank*=1+cash[i]/100*(d[i+1]-d[i]).days/360
  if au:au*=g[i+1]/g[i]
  for k in list(pos):
   if np.isfinite(p[i+1,k]) and np.isfinite(p[i,k]):pos[k]*=p[i+1,k]/p[i,k]
   else:missing.add(names[k]);bank+=pos.pop(k)
  val=bank+au+sum(pos.values())
  if full or month[i]:
   share=(.8 if y[i-2]<y[i-65] else .5) if gold else 0
   net=val
   for _ in range(6):
    new={k:net*v for k,v in tgt.items()} if full else pos
    goldval=(net-sum(new.values()))*share
    amt=sum(abs(new.get(k,0)-pos.get(k,0)) for k in pos.keys()|new.keys())+abs(goldval-au)
    net=val-amt*fee
   turn+=amt/val;pos=new;au=goldval;bank=net-sum(new.values())-au;val=net
   trades+=int(full)
  nav.append(val)
 return np.array(nav),turn,trades,events,missing,unknown
def metric(x):
 return [round(100*((x[-1]/x[0])**(252/(len(x)-1))-1),3),round(100*(x/np.maximum.accumulate(x)-1).min(),3),round(np.log(x[1:]/x[:-1]).mean()/np.log(x[1:]/x[:-1]).std()*np.sqrt(252),3)]
