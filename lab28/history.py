"""From repo root, after lab18 prepare. No network."""
import sys,zipfile,hashlib
from pathlib import Path
import duckdb
out=Path('lab28')
z=Path(sys.argv[1])/'input/sp500-pqm-research.zip'
assert hashlib.sha256(z.read_bytes()).hexdigest()=='b47ce438a4c1c2a2876f6292a71aefadaa2dcbd26b839595a7bc6b7565e2eb1a'
with zipfile.ZipFile(z) as f:
    for name in ['members.parquet','crsp_identity.csv','full_check_flagged.csv']:
        f.extract('assets/'+name,z.parent)
import os
out=out.resolve()
os.chdir(z.parent)
db=duckdb.connect()
q=db.execute
q("""
set threads=3;
create view p as select * from 'data/prices.parquet';
create view m as select * from 'data/universe/membership_intervals.parquet';
create view nt as select distinct ticker,date from 'data/no_trade_days.csv';
create table d as select date from p where ticker='SPY' and year(date) between 2000 and 2009;
create table u as select d.date,m.ticker,m."end" as removal from d join m
 on d.date>=m.start and (m."end" is null or d.date<m."end");
create table s as select * from 'assets/members.parquet' where year(date) between 2000 and 2009;
create table pairs as select s.date,s.ticker from s
 except select s.date,m.ticker from (select distinct date from s) s join m
 on s.date>=m.start and (m."end" is null or s.date<m."end");
create table reverse_pairs as select s.date,m.ticker from (select distinct date from s) s join m
 on s.date>=m.start and (m."end" is null or s.date<m."end") except select * from s;
create table marks as select u.*,p.source,p.adj_close,nt.date is not null as blocked,
 f.diff_pp from u left join p using(ticker,date) left join nt using(ticker,date)
 left join (select label ticker,date,max(abs(diff_pp)) diff_pp from 'assets/full_check_flagged.csv' group by all) f using(ticker,date);
create table ids as select ticker,min(date) lo,max(date) hi from u group by ticker;
create table links as select ids.*,count(distinct permno) n,count(distinct permno)
 filter(where "first"<=lo and "last">=hi) span,max(rivals) rivals
 from ids left join 'assets/crsp_identity.csv' on ticker=label group by all;
create table exits as with e as (select ticker,removal,max(date) member_last,
 max(date) filter(where not blocked and adj_close>0) last_in
 from marks where year(removal) between 2000 and 2009 group by all)
 select e.*,min(p.date) filter(where p.date>=removal and p.adj_close>0 and nt.date is null and source!='carried-patch') next_mark
 from e left join p using(ticker) left join nt on p.ticker=nt.ticker and p.date=nt.date group by all;
""")
assert q('select count(*),count(distinct (ticker,date)) from u').fetchone()==(q('select count(*) from marks').fetchone()[0],)*2
assert q('select count(distinct date) from u').fetchone()==q('select count(*) from d').fetchone()
def save(name,sql):
    x=q(sql).df()
    x.to_csv(out/(name+'.csv'),index=False,date_format='%Y-%m-%d')
    return x
a=save('years','''with daily as (select date,count(*) n from u group by date),
 size as (select year(date) y,count(*) sessions,min(n) smallest,max(n) largest from daily group by all)
 select year(date) y,sessions,smallest,largest,count(*) member_days,count(distinct ticker) labels,
 count(*) filter(where adj_close is null or not isfinite(adj_close) or adj_close<=0) bad_price,
 count(*) filter(where blocked) no_trade,count(*) filter(where source='carried-patch') carried,
 count(diff_pp) flagged,count(*) filter(where diff_pp>2) severe
 from marks join size on year(date)=size.y group by all order by 1''')
print(a.to_string(index=False))
save('exit_queue',"""select *,case when last_in is null or last_in<member_last then 'stale'
 when next_mark is null then 'no_later_mark' when next_mark>removal+interval 7 day then 'late'
 else 'quote_only' end status from exits order by removal,ticker""")
save('exceptions',"""select date,ticker,source,blocked,round(diff_pp,5) diff_pp from marks
where blocked or diff_pp is not null or adj_close is null or adj_close<=0 or not isfinite(adj_close) order by date,ticker""")
save('links','select * from links order by ticker')
print(q('select (select count(distinct date) from s),(select count(*) from pairs),(select count(*) from reverse_pairs),count(*),sum(n=1),sum(span=1),sum(span=1 and rivals=0) from links').fetchall())
print(q("select count(*) from m where year(\"end\") between 2000 and 2009").fetchall())
assert q('select count(*) from pairs').fetchone()==q('select count(*) from reverse_pairs').fetchone()==(0,)
assert q('select count(*) from exits').fetchone()==(286,)
assert q('select count(*) from d').fetchone()==(2515,)
save('thin_days','select date,count(*) as n from u group by date having count(*)<500 order by date')
save('sources','select source,count(*) member_days from marks group by source order by source')
save('identity_review',"""select ids.ticker,lo,hi,permno,"first","last",rivals from ids join 'assets/crsp_identity.csv'
 on ticker=label where "first">lo or "last"<hi or rivals>0 order by ticker""")
mrk,sgp=q("""select max(close) filter(where ticker='MRK'),max(close) filter(where ticker='SGP-200911')
from p where date=date '2009-11-03'""").fetchone()
assert abs(sgp-28.15)<.001 and abs(mrk-29.265266)<.001 and round(10.50+.5767*30.67,2)==28.19
