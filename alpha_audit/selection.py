import duckdb
c=duckdb.connect('audit.db')
q=c.execute
q("""create or replace table guess as select s,regexp_replace(s,'-[0-9]{6}$','') k from read_csv_auto('coverage.csv') where s similar to '.*-[0-9]{6}' and matched=0 union all values ('SIVB','SIVBQ'),('SKYD','PARA'),('CTRA','COG'),('WBD','DISCA'),('BBWI','LB'),('VTRS','MYL'),('DAY','CDAY'),('LIN','PX'),('APTV','DLPH'),('BKR','BHGE'),('HWM','ARNC')""")
q("""create or replace table gp as select datetime::date d,coin k,close/lag(close) over w -1 gr,lag(datetime) over w pd from 'kline_1d_us_*.parquet' where coin in (select k from guess) window w as(partition by coin order by datetime)""")
q("""copy (select g.s,g.k,count(*) n,countif(abs(gr-rr)<=.001) aligned,round(max(abs(gr-rr)),4) maxgap from guess g join gp using(k) join r on r.s=g.s and gp.d=r.d and gp.pd=r.prev join 'm.parquet' m on r.s=m.ticker and r.d>=m.start and (m.end is null or r.d<m.end) anti join a on a.s=r.s and a.d=r.d group by all order by n desc) to 'aliases.csv' (header)""")
import duckdb,numpy as np,pandas as pd
c=duckdb.connect('audit.db')
q=c.execute
print(q("select count(*),sum(n) from read_csv_auto('aliases.csv') where aligned=n and n>=250").fetchall())
print(q("select countif(sp is not null or stock_splits not in (0,1) or x>0 or dividends>0),countif(abs((1+rr)*(1+r2)-(1+ar)*(1+a2))<.001 and dd=nx) from (select *,lead(rr) over w r2,lead(ar) over w a2,lead(prev) over w nx,d dd from a window w as(partition by s order by d)) where member and b>100").fetchall())
rows=[];daily=[]
for y in range(2017,2026):
 end=str(q(f"select max(d) from r where year(d)={y}").fetchone()[0])
 z=q(f"""with cal as (select distinct d,lag(d) over(order by d) pr from (select distinct d from r)), u as (select ticker s from 'm.parquet' where start<='{end}' and ("end" is null or "end">'{end}'))
 select u.s,cal.d,r.rr,a.ar from u cross join cal left join r on r.s=u.s and r.d=cal.d and r.prev=cal.pr left join a on a.s=u.s and a.d=cal.d and a.prev=cal.pr where year(cal.d)={y} order by u.s,cal.d""").df()
 store={}
 def signals(k):
  v=z.pivot(index='d',columns='s',values=k).dropna(axis=1)
  p=(1+v).cumprod()
  delta=p.diff()
  ups=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean()
  dns=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
  store[k]=[ (ups/(ups+dns)>=.7).iloc[199:],(p>p.rolling(200).mean()).iloc[199:] ]
  delta=p.diff();up=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean().iloc[-1];dn=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean().iloc[-1]
  return pd.DataFrame({'ret':p.iloc[-1]-1,'hot':up/(up+dn)>=.7,'trend':p.iloc[-1]>p.tail(200).mean()}).sort_values('ret',ascending=False)
 r=signals('rr');a=signals('ar');b=r.loc[r.index.isin(a.index)]
 daily.append([y,store['ar'][0].size,*[(x[b.index]!=v[b.index]).values.sum() for x,v in zip(store['rr'],store['ar'])]])
 def ids(v):return ' '.join(v.index[:6])
 def overlap(x,v,k=6):return len(set(x.index[:k])&set(v.index[:k]))
 print(y,len(r),len(a),overlap(r,b),overlap(b,a),overlap(b,a,20),sum(b.hot!=a.hot[b.index]),sum(b.trend!=a.trend[b.index]),ids(r),ids(a))
 rows.append([y,len(r),len(a),overlap(r,b),overlap(b,a),overlap(b,a,20),sum(b.hot!=a.hot[b.index]),sum(b.trend!=a.trend[b.index]),ids(r),ids(b),ids(a),b.ret.corr(a.ret,method='spearman')])
pd.DataFrame(rows,columns='year ref_n common_n universe6 price6 price20 rsi_diff ma_diff ref6 common_ref6 ap6 rho'.split()).to_csv('ranks.csv',index=False)
print('daily',np.sum(daily,axis=0))
print(pd.read_csv('ranks.csv').sum(numeric_only=True))
for row in rows:
 y=row[0]+1
 if set(row[8].split())==set(row[10].split()):continue
 vals=[]
 for names in [row[8],row[10]]:
  data=q(f"select s,count(rr),product(1+rr)-1 from r where year(d)={y} and s in {tuple(names.split())} group by s").fetchall()
  assert len(data)==6 and all(t[1]==q(f'select count(distinct d) from r where year(d)={y}').fetchone()[0] for t in data)
  vals.append(np.mean([t[2] for t in data]))
 print(y,vals,vals[1]-vals[0])
