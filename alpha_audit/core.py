import duckdb,json
q=duckdb.connect("audit.db",read_only=True).execute
t=json.load(open('targets'))['rows']
ranks={}
for y in range(2016,2025):
 a=q(f"""with e as (select max(date) d from 'ref.parquet' where year(date)={y}),p as (select max(date) d from 'ref.parquet' where year(date)={y-1}) select v.ticker from 'ref.parquet' v join 'ref.parquet' u using(ticker) join 'm.parquet' m using(ticker),e,p where v.date=e.d and u.date=p.d and m.start<=e.d and (m.end>e.d or m.end is null) order by v.adj_close/u.adj_close desc,v.ticker limit 10""").fetchall()
 ranks[y+1]=[i[0] for i in a[:6]]
import sys,pandas as pd,numpy as np
sys.path.insert(0,'live2027')
from signal_engine import market_step,basket_month_end,evaluate
from data_gate import archived_rsi14_last
from collections import Counter
b3=dict(enumerate(['NVDA OKE FCX','NRG ALGN WYNN','AMD ABMD AAP','AMD TGT CPRT','TSLA NVDA ALB','DVN BBWI MRNA','OXY FSLR STLD','NVDA META RCL','PLTR VST UAL'],2017))
names=sorted(set(sum(ranks.values(),[])+sum([s.split() for s in b3.values()],[])+['SPY','F','FANG']))
p=q(f"select date,ticker,adj_close from 'ref.parquet' where date>='2014-01-01' and date<'2026-01-01' and ticker in {tuple(names)}").df().pivot(index='date',columns='ticker',values='adj_close').dropna(subset=['SPY'])
def rebuild(admit=True,swap=False):
 market=dict(market_on=False,lock_top6=False,under_97_streak=0)
 prev=frozenset();rows=[];missing=set()
 for i in range(200,len(p)-1):
  d,e=p.index[i:i+2];y=e.year
  eom=d.month!=e.month
  v=p.SPY.iloc[i-199:i+1].tolist()
  market=market_step(market,v[-1],sum(v)/200,sum(v[-50:])/50,eom)
  if y<2017:continue
  if d.year!=y:
   base=[ranks[y][:3]+b3[y].split(),ranks[y][:]]
   if swap=='single' and y==2022:base[1][-1]='F'
   if swap is True and y==2022:base=[['DVN','MRO','MRNA','DVN','MRNA','FTNT'],['DVN','MRO','MRNA','FTNT','F','FANG']]
   bases=[{k:n/6 for k,n in Counter(z).items()} for z in base]
   overlays=[None,None]
  if eom:
   for mode,b in enumerate(bases):
    h={k:p[k].iloc[i-149:i+1].tolist() for k in b}
    if not all(np.isfinite(v).all() for v in h.values()):
     missing.add((y,mode));overlays[mode]=None;continue
    overlays[mode]=basket_month_end(h,b,{})
  target={};rsi={}
  if market['market_on']:
   j=int(market['lock_top6']);o=overlays[j]
   assert o is not None,(e,j)
   target={k:v*o['vol_factor']*o['stock_state'][k] for k,v in bases[j].items()}
   rsi={k:archived_rsi14_last(p[k].iloc[:i+1].tolist()) if admit else 50 for k in target if k not in prev}
  ad=evaluate(prev,target,rsi,missing_policy='live_candidate')
  prev=ad.admitted;rows.append((str(e.date()),ad.target))
 print('inactive unavailable',missing)
 return pd.DataFrame([v for k,v in rows],index=[k for k,v in rows]).fillna(0)
archive=pd.DataFrame([dict(w) for d,e,w in t if '2017'<=e<'2026'],index=[e for d,e,w in t if '2017'<=e<'2026']).fillna(0)
def compare(b):
 x,y=b.align(archive,fill_value=0)
 err=(x-y).abs().max(axis=1)>1e-8
 print(len(b),sum(err),err.groupby(err.index.str[:4]).sum().to_dict())
 if sum(err):
  i=err[err].index[0];print(i,x.loc[i][x.loc[i]>0].to_dict(),y.loc[i][y.loc[i]>0].to_dict())
b=rebuild();compare(b);compare(rebuild(False))
b.to_csv('rebuilt.csv')
repl=rebuild(True,True);repl.to_csv('swap.csv')
x1,y1=b.align(archive,fill_value=0);delta=x1-y1
print(delta.loc[delta.abs().max(axis=1)>1e-9,delta.abs().max()>1e-9])
rebuild(True,'single').to_csv('single.csv')
