import duckdb
c=duckdb.connect('audit.db')
q=c.execute
q("set threads=4")
q("""create or replace table miss as select r.d,r.s,r.prev,rr from r join 'm.parquet' m on r.s=m.ticker and r.d>=m.start and (m.end is null or r.d<m.end) anti join a using(d,s) where rr is not null""")
q("""create or replace table pool as select coin k,datetime::date d,lag(datetime::date) over w pd,close/lag(close) over w-1 gr from 'kline_1d_us_*.parquet' window w as(partition by coin order by datetime)""")
q("""copy (with hits as (select s,k,count(*) n from miss join pool using(d) where pd=prev and abs(rr)>.005 and abs(rr-gr)<.0005 group by all having count(*)>=10), z as (select s,k,n,count(*) obs,countif(abs(rr-gr)<=.001) good,round(max(abs(rr-gr)),5) worst,min(d) first_d,max(d) last_d from hits join miss using(s) join pool using(d,k) where pd=prev group by all) select * from z qualify row_number() over(partition by s order by n desc,k)<=3 order by s,n desc) to 'finger.csv' (header)""")
