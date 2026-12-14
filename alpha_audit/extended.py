import duckdb,numpy as np,pandas as pd
c=duckdb.connect('audit.db')
q=c.execute
def show(sql): print(q(sql).fetchall())
show("select count(distinct (d,s)),count(distinct s) from miss join 'finger.csv' f using(s) join pool using(d,k) where good>=obs*.95 and obs>=60 and pd=prev")
for y in (2020,2021):
 old,n=q(f"""select product((1+gr)*(1+coalesce(dividend,0)/close)),count(*) from pool join 'kline_1d_us_{y}.parquet' on k=coin and d=datetime left join 'dividends_us.parquet' on k=symbol and d=date where k='LB-202108' and year(d)={y}""").fetchone()
 new,m=q(f"select product(1+ar),count(*) from a where s='BBWI' and year(d)={y}").fetchone()
 line=q(f"""select product(1+ar) f from a join 'm.parquet' on s=ticker where year(d)={y} and start<='{y}-12-31' and ("end" is null or "end">'{y}-12-31') group by s having count(*)=(select count(distinct d) from r where year(d)={y}) order by f desc limit 1 offset 5""").fetchone()[0]
 print(y,n,m,old,new,line,3*(line/(old*new)*79.92-66) if new else None)
for y in (2018,2024):
 q(f"create or replace temp view f as from 'financials_us_{y}.parquet'")
 show("""select count(*),count(distinct accn),countif(available::date<"end"),countif(available is null) from f""")
 show("""select count(*),countif(n>1) from (select cik,item,start,"end",unit,span,count(distinct value) n from f group by all having count(distinct accn)>1)""")
 show(f"""with u as (select distinct ticker from 'm.parquet' where start<='{y}-12-31' and ("end" is null or "end">'{y}-12-31')),g as (select coin,datetime,total_assets from 'fundamentals_1d_us_{y}.parquet' join u on coin=ticker where total_assets is not null), h as (select g.*,bool_or(f.value=g.total_assets) ok from g left join 'ciks_us.parquet' on coin=symbol and datetime::date between "from" and "to" left join f using(cik) where f.available=g.datetime and f.item='total_assets' group by all) select (select count(*) from u),(select count(distinct coin) from g),(select count(*) from g),count(*),countif(ok) from h""")
import json
dates=pd.DatetimeIndex(q("select distinct d from r order by d").df().d)
rr=q("select d,s,rr from r where s in ('GLD','FANG','F','SBNY','BBWI')").df().pivot(index='d',columns='s',values='rr').reindex(dates)
wt=q("select d,s,w from t").df().pivot(index='d',columns='s',values='w').reindex(dates).fillna(0)
ret=q("select e,sum(w*rr) z from paired group by e").df().set_index('e').z.reindex(dates,fill_value=0)
g=rr.GLD.fillna(0)
assert g.isna().sum()==0
cash=1-wt.sum(axis=1)
out=[]
def stats(tag,w,v,cost=10):
 fee=w.diff().abs().sum(axis=1).shift(fill_value=0)*cost/10000
 net=v-fee
 nav=(1+net).cumprod()
 out.append([tag,cost,nav.iloc[-1]**.1-1,(nav/nav.cummax()-1).min(),net.mean()/net.std()*np.sqrt(252),*(np.prod(1+net[dates.year==y])-1 for y in range(2016,2026))])
for cost in (0,10,30):
 stats('target',wt,ret,cost)
 for tag,mapping in [('one',{'SBNY':'FANG'}),('both',{'SBNY':'FANG','BBWI':'F'}),('reverse',{'SBNY':'F','BBWI':'FANG'})]:
  w=wt.copy();v=ret.copy()
  for s,k in mapping.items():
   w[k]=w[s];w[s]=0
   v+=((rr[k]-rr[s])*wt[s].shift()).fillna(0)
  stats(tag,w,v,cost)
macro=q("select datetime,cpi_yoy from 'macro_1d_us_*.parquet' order by datetime").df().set_index('datetime').cpi_yoy
m=macro[macro.diff()!=0]
print('macro',len(m),sum(m.index.weekday>=5))
for lag in [0,1,5]:
 sig=(m.diff()<0).astype(float).reindex(dates,method='ffill').fillna(0).shift(lag,fill_value=0)
 for tag,u in [('gold',cash),('cool'+str(lag),cash*sig),('half',cash*.5)]:
  if lag and not tag.startswith('cool'):continue
  stats(tag,wt.assign(GLD=u),ret+u.shift(fill_value=0)*g)
res=pd.DataFrame(out,columns=['tag','cost','cagr','dd','sharpe',*range(2016,2026)])
res.to_csv('stress.csv',index=False)
print(res[['tag','cost','cagr','dd','sharpe',2022]].round(5).to_string(index=False))
for name in ['target','gold','half','cool1']:
 a=res[(res.tag==name)&(res.cost==10)].iloc[0]
 print(name,[round(np.prod(1+a[list(range(i,j))])**(1/(j-i))-1,5) for i,j in [(2016,2024),(2024,2026)]])
print('gold RR')
show("select count(*),max(b),countif(b>10) from a where s='GLD'")
show("select count(*),countif(dayofweek(datetime) in (0,6)) from 'macro_1d_us_*.parquet'")
rf=q("select datetime,month1 from 'treasury_1d_us_*.parquet' order by datetime").df().set_index('datetime').month1.reindex(dates,method='ffill').shift(2).fillna(0)/36500*dates.to_series().diff().dt.days.fillna(0)
gap=q("select d,ar from a where s='GLD'").df().set_index('d').ar.reindex(dates,fill_value=0)
out=[]
sig=(m.diff()<0).astype(float).reindex(dates,method='ffill').fillna(0).shift(1,fill_value=0)
for src,x in [('ref',g),('ap',gap)]:
 for tag,scale,u in [('bill',1,0*cash),('half',1,.5*cash),('all',1,cash),('cpi',1,cash*sig),('floor',.9,.1+.9*cash)]:
  w=wt*scale
  left=1-w.sum(axis=1)-u
  assert left.min()>-1e-8
  stats(src+'_'+tag,w.assign(GLD=u),scale*ret+u.shift(fill_value=0)*x+left.shift(fill_value=0)*rf)
res=pd.DataFrame(out,columns=['tag','cost','cagr','dd','sharpe0',*range(2016,2026)])
res['early']=(1+res[list(range(2016,2024))]).prod(axis=1)**(1/8)-1
res['wins']=(res[list(range(2016,2026))]>res.iloc[0][list(range(2016,2026))]).sum(axis=1)
res.to_csv('reserve.csv',index=False)
print(res[['tag','cagr','dd','sharpe0','early','wins',2022]].round(5).to_string(index=False))
print('cash mean',cash.mean())
for y in (2018,2024):
 show(f"""with u as (select distinct ticker from 'm.parquet' where start<='{y}-12-31' and ("end" is null or "end">'{y}-12-31')),g as (select coin,datetime,total_assets from 'fundamentals_1d_us_{y}.parquet' join u on coin=ticker where total_assets is not null), h as (select g.*,arg_max(f.value,f.end) actual from g left join 'ciks_us.parquet' on coin=symbol and datetime::date between "from" and "to" left join 'financials_us_{y}.parquet' f using(cik) where f.available=g.datetime and f.item='total_assets' group by all) select count(*),countif(actual=total_assets) from h""")
out=[]
for src,x in [('ref',g),('ap',gap)]:
 for tag,u in [('all',cash),('half',.5*cash),('bill',0*cash)]:
  stats(src+tag,wt.assign(GLD=u),ret+u.shift(fill_value=0)*x+(cash-u).shift(fill_value=0)*rf,30)
print([(a[0],round(a[2],5),round(a[3],5)) for a in out])
