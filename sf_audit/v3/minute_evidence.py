"""Secondary minute witnesses for five target dates, covering two delisted issuers.
Usage: python minute_evidence.py v2_panel monthly_folder outdir
Use the four ohlcv_YYYY-MM.parquet files from
https://huggingface.co/datasets/Ashutosh53/OHLCV-1m/tree/c3caa828b462249015462ef9a13f20271fe1b873/data
Vendor metadata attributes the bars to Finnhub. No exchange flags are available.
The observation at 16:00 or 16:01 is a price check only. The 09:30 to 15:59
New York volume sum is an activity witness, not consolidated or executable size.
"""
from pathlib import Path
import duckdb,hashlib,sys
hashes={
'2007-02':'f013f1a33668a2d04b258b68ac82ec9a3f59466eeee9cb2a635cc93ce77beb89',
'2007-03':'c10c8b163161f666f08315f49d5cefe4344c4cbc321083f2458e6484e0123856',
'2009-06':'9605a0ef32d24515ac8a3d74d8d7963371c33dcf60a281023d6f3d3bd444b26a',
'2009-07':'de426b6150d86a00a7aeeac786937d8b9f6a6252830411a60d9826fbd3fedd71'}
def run(panel,src,d):
 d.mkdir(exist_ok=True,parents=True)
 c=duckdb.connect()
 q=c.sql
 q("SET threads=3")
 q("SET memory_limit='2GB'")
 q("SET TimeZone='America/New_York'")
 c.read_parquet(str(panel)).create_view('m')
 for month,h in hashes.items():
    p=src/f'ohlcv_{month}.parquet'
    with p.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=h:raise ValueError(month)
    c.read_parquet(str(p)).create_view('mins',replace=True)
    t='PD' if month.startswith('2007') else 'SGP'
    op='insert into bars' if month!='2007-02' else 'create temp table bars as'
    q(f"""{op} select ticker sym, timestamp at time zone 'America/New_York' ts,
          open op,high hi,low lo,close cl,volume qty from mins where ticker='{t}'""")
 q("""create temp table profile as with v as (
        select *,ts::date date,ts::time tm from bars where qty>0 and floor(qty)=qty and
        isfinite(qty) and op>0 and lo>0 and lo<=least(op,cl) and greatest(op,cl)<=hi)
      select sym,date,count(*) valid_bars,count(distinct ts) distinct_minutes,
       count(*) filter(where tm>=time '09:30:00' and tm<time '16:00:00') regular_minutes,
       sum(qty) filter(where tm>=time '09:30:00' and tm<time '16:00:00') regular_qty,
       min(tm) filter(where tm between time '16:00:00' and time '16:01:00') witness_time,
       arg_min(cl,tm) filter(where tm between time '16:00:00' and time '16:01:00') witness_price,
       arg_min(qty,tm) filter(where tm between time '16:00:00' and time '16:01:00') witness_qty,
       max(hi) filter(where tm between time '09:30:00' and time '16:01:00') peak,
       min(lo) filter(where tm between time '09:30:00' and time '16:01:00') trough
       from v group by 1,2""")
 q("""create temp table verified as select p.*,m.ticker,m.security_id,m.close,
     abs(p.witness_price-m.close)<=.005001 exact_match
     from profile p join m on p.date=m.date and m.ticker=case p.sym when 'PD' then 'PD-200703' when 'SGP' then 'SGP-200911' end
     where m.price_pass and m.volume is null""")
 q("""select sym,ticker,min(date) first_day,max(date) last_day,count(*) n,
        countif(close between trough-.005001 and peak+.005001) within_range,
        count(witness_price) with_closing_bar,countif(exact_match) matches
        from verified group by all order by 1""").write_csv(str(d/'minute_overlap.csv'),header=True)
 q("""create temp table selected as select * from verified
    where date in ('2007-02-01','2007-03-01','2009-06-01','2009-06-19','2009-07-01')
      and exact_match and regular_minutes>=300 and regular_qty>0 and witness_qty>0
      and valid_bars=distinct_minutes""")
 if q('select count(distinct date),count(*) from selected').fetchone()!=(5,5):raise ValueError('checks')
 q('select * from selected order by date').write_csv(str(d/'minute_targets.csv'),header=True)
 q("""select date,ticker,security_id,sym archive_symbol,'OHLCV_1M' archive_source,
         witness_price::double archive_close,regular_qty::double archive_volume,
         'NY_0930_1559_MINUTE_SUM' volume_basis from selected order by security_id,date""").write_parquet(str(d/'minute_activity.parquet'),compression='zstd')
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
