import duckdb as db,json
c=db.connect('audit.db')
q=c.execute
q("set threads=4")
q("create or replace table t(d date,s varchar,w double)")
c.executemany('insert into t values (?,?,?)',[(e,s,v) for _,e,w in json.load(open('targets'))['rows'] if '2016'<=e<'2026' for s,v in w if v>0])
q("""create or replace table r as select date::date d,ticker s,case when ticker='CVC-201606' then 'CVC' else ticker end k,adj_close/lag(adj_close) over w-1 rr,lag(date) over w prev,stock_splits,dividends,source from 'ref.parquet' where year(date) between 2016 and 2025 window w as(partition by ticker order by date)""")
q("""create or replace table p as select datetime::date d,coin k,close,lag(close) over w pc,lag(datetime) over w pd from 'kline_1d_us_*.parquet' where coin in (select k from r) window w as(partition by coin order by datetime)""")
q("""create or replace table a as with z as (select r.*,p.close,p.pc,p.pd,sp,x,w,m.ticker is not null as member,case when pd=prev and pc>0 then close/pc-1 end raw from r left join p using(d,k)
left join (select symbol k,date d,product(numerator/denominator) sp from 'splits_us.parquet' group by all) using(d,k)
left join (select symbol k,date d,sum(dividend) x from 'dividends_us.parquet' group by all) using(d,k)
left join t using(d,s) left join 'm.parquet' m on r.s=m.ticker and r.d>=m.start and (m.end is null or r.d<m.end))
select *, (1+raw)*coalesce(sp,1)-1 sr,(close+coalesce(x,0))*coalesce(sp,1)/pc-1 as ar,abs(ar-rr)*10000 b from z where raw is not null and rr is not null""")
import numpy as np
q("""create or replace table paired as with cal as (select distinct d from r),n as(select d,lead(d) over(order by d) e from cal)
select t.*,n.e,r.rr,a.ar,a.b from t join n using(d) left join r on r.d=n.e and r.s=t.s and r.prev=t.d left join a on a.d=n.e and a.s=t.s and a.prev=t.d where n.e is not null""")
for sql in ["select count(*),count(rr),count(ar),countif(b>10),max(b) from paired","select s,count(*) from paired where ar is null group by s","select count(*),countif(abs(raw-rr)>.01),countif(abs(sr-rr)>.01),countif(b>100),countif(b>10) from a where member","select count(*) from r join 'm.parquet' m on r.s=m.ticker and d>=m.start and (m.end is null or d<m.end) where rr is not null","select count(*),max(z) from (select d,sum(w) z from t group by 1)"]:
 print(q(sql).fetchall())
for col in ['rr','coalesce(ar,rr)','coalesce(ar,0)']:
 v=np.array([x[0] for x in q(f"select coalesce(sum(w*{col}),0) from (select distinct d as e from r) left join paired using(e) group by e order by e").fetchall()])
 nav=np.cumprod(1+v)
 print(col,len(v),nav[-1]**.1-1,min(nav/np.maximum.accumulate(nav))-1,v.mean()/v.std(ddof=1)*252**.5)
q("copy (select s,count(*) n,count(b) matched,coalesce(countif(b>100),0) large_error from (select r.s,a.b from r join 'm.parquet' m on r.s=m.ticker and d>=m.start and (m.end is null or d<m.end) left join a using(d,s) where r.rr is not null) group by s order by n-matched desc,s) to 'coverage.csv' (header)")
q("copy (select d,s,rr,ar,b,sp,x,stock_splits,dividends from a where member and b>100 order by b desc) to 'exceptions.csv' (header)")
