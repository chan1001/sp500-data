exec(open('gated.py').read().rsplit('rows=[]',1)[0])
from decimal import Decimal
from planner import floor_qty
idx=dates.year>=2019;dd=dates[idx]
swap=pd.read_csv('swap.csv',index_col=0,parse_dates=True)
symbols=sorted(set(reb.columns)|set(swap.columns))
raw=q(f"""select datetime,coin,close from 'kline_1d_us_*.parquet' where coin in {tuple(symbols+['GLDM'])} and year(datetime)>=2018""").df().pivot(index='datetime',columns='coin',values='close')
raw['SBNY']=q("select date,close from 'ref.parquet' where ticker='SBNY'").df().set_index('date').close
raw=raw[symbols+['GLDM']]
sp=q("select date,numerator/denominator r from 'splits_us.parquet' where symbol='GLDM'").df().set_index('date').r
gm=(1+raw.GLDM.pct_change(fill_method=None))*sp.reindex(raw.index,fill_value=1)-1
pr=raw.reindex(dd).to_numpy()
stk=q(f"select date,ticker,adj_close from 'ref.parquet' where ticker in {tuple(symbols)} and year(date)>=2018").df().pivot(index='date',columns='ticker',values='adj_close').reindex(index=dates,columns=symbols).pct_change(fill_method=None).loc[dd]
ret=np.column_stack([stk,gm.loc[dd],rf.loc[dd]])
def run(weights,k,cap,bp,delay,whole):
 w=weights.reindex(index=dd,columns=symbols,fill_value=0).values*(.9 if k=='B' else 1)
 full=np.r_[True,(abs(np.diff(w,axis=0))>1e-9).any(axis=1)|(np.diff(dd.year)!=0)]
 ev=full|np.r_[True,np.diff(dd.month)!=0]
 h=np.zeros(ret.shape[1]);h[-1]=cap;nav=[];pending=None;fee=bp/1e4;blocked=0
 def roundlot(v):
  if not whole:return v
  ids=np.flatnonzero(v>1e-7);b=np.zeros_like(v)
  for j in ids:
   assert np.isfinite(px[j]) and px[j]>0,(dd[i],raw.columns[j])
   b[j]=float(floor_qty(Decimal(str(v[j]/px[j]+1e-10)),Decimal(1)))*px[j]
  return b
 def buy(v):
  b=roundlot(v*min(1,h[-1]/max(1e-12,v.sum()*(1+fee))))
  h[:-1]+=b;h[-1]-=sum(b)*(1+fee)
 for i,r in enumerate(ret):
  assert np.isfinite(r[h>1e-6]).all()
  h*=1+np.nan_to_num(r);px=pr[i]
  if ev[i]:
   pending=None;available=h[-1]
   stocks=w[i]*sum(h) if full[i] else h[:-2].copy()
   target=np.r_[stocks,max(0,sum(h)-stocks.sum())*rrules[k][idx][i]]
   sell=roundlot(np.maximum(h[:-1]-target,0));sell=np.where(target==0,h[:-1],sell)
   h[:-1]-=sell;h[-1]+=sum(sell)*(1-fee)
   v=roundlot(np.maximum(target-h[:-1],0))
   if delay and v.sum()*(1+fee)>available and sell.sum()>0:
    blocked+=1
    budget=available+max(0,h[-1]-available)*{1:0,2:0,3:.5}[delay]
    if delay==1:pending=v
    else:
     b=roundlot(v*min(1,budget/max(1e-12,v.sum()*(1+fee))))
     h[:-1]+=b;h[-1]-=sum(b)*(1+fee)
     assert h[-1]>=-1e-5
     pending=np.maximum(0,v-b)
   else:buy(v)
  elif pending is not None:
   buy(pending);pending=None
  assert min(h)>-1e-5
  nav.append(h.sum())
 n=np.r_[1,np.array(nav)/cap]
 annual=[n[dd.year.searchsorted(y+1)]/n[dd.year.searchsorted(y)]-1 for y in range(2019,2026)]
 return annual+[n[-1]**(1/7)-1,min(n/np.maximum.accumulate(n))-1,blocked,n[dd.year.searchsorted(2023)]/n[dd.year.searchsorted(2022)]-1]
for pct in (75,80,90):
 rrules['CN'+str(pct)]=np.minimum(rrules['CN'],pct/100)
out=[]
for cap,bp in [(100000,10),(10000,10),(100000,30)]:
 for k in rrules:
  for d in range(4):out.append([k,cap,bp,d,*run(reb,k,cap,bp,d,1)])
b=pd.DataFrame(out,columns=['rule','capital','bp','method',*range(2019,2026),'cagr','dd','delays','check22'])
assert np.allclose(b.check22,b[2022])
b.drop(columns='check22').to_csv('budget.csv',index=False)
print(b.query('capital==100000 and bp==10').pivot(index='rule',columns='method',values='cagr').round(5))
