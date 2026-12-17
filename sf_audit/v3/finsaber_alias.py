"""Bound two historical aliases, using the same tests as finsaber.py.
Usage: python finsaber_alias.py v2_panel daily_csv outdir prior_activity.parquet wyeth_activity.parquet finsaber_activity.parquet
Only derives additional trade activity within previously observed price episodes.
These identifiers are for retrospective historical alignment and must never bridge a spin-off or share exchange.
"""
from pathlib import Path
import duckdb, hashlib, sys
def run(panel,daily,out,*prior):
    out.mkdir(exist_ok=True,parents=True)
    with daily.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!='f67e3972dceefbbdf6c17b84b30957a7b83518401955fff8ae0bc4ae206fa83f':raise ValueError('CSV hash mismatch')
    c=duckdb.connect()
    q=c.sql
    q("set threads=4")
    q("set memory_limit='2GB'")
    c.read_parquet(str(panel)).create_view('m')
    c.read_parquet([str(p) for p in prior]).create_view('prior')
    c.read_csv(str(daily),header=True).create_view('datafile')
    q("""create temp table j as
    select m.date,m.ticker,m.security_id,m.close,year(m.date) yr, f.symbol archive_symbol,f.close archive_close,
           f.volume archive_volume,f.open op,f.high hi,f.low lo,abs(f.close-m.close)<=.005001 ok
    from m join datafile f on f.date=m.date and
      ((m.ticker='SKYD' and f.symbol='CBS' and m.date between '2000-01-03' and '2005-12-30')
      or (m.ticker='WNDXQ-200611' and f.symbol='WIN' and m.date between '2000-01-03' and '2004-12-02'))
    where m.price_pass and m.volume is null and m.ticker=m.security_id""")
    if q("select count(*)-count(distinct (date,security_id)) from j").fetchone()[0]:raise ValueError('duplicates')
    q("""create temp table o as select ticker,archive_symbol,yr,min(date) first_day,max(date) last_day,
      count(*) n,sum(ok)::int matched,count(distinct close) filter(where ok) matched_levels,
      n>=60 and matched/n>=.98 and matched_levels>=20 admitted from j group by all""")
    q("""create temp table final as select j.date,j.ticker,j.security_id,j.archive_symbol,
        'FINSABER' archive_source,j.archive_close::double archive_close,
        j.archive_volume::double archive_volume,'SOURCE_UNITS' volume_basis
       from j join o using (ticker,archive_symbol,yr)
       anti join prior using(security_id,date)
       where admitted and ok and archive_volume>0 and floor(archive_volume)=archive_volume and lo>0
         and hi>0 and lo<=least(op,archive_close) and greatest(op,archive_close)<=hi and op>0""")
    q("select * from final order by security_id,date").write_parquet(str(out/'finsaber_alias.parquet'),compression='zstd')
    q("""select o.*,coalesce(added,0) added from o left join
        (select year(date) yr, ticker, count(*) added from final group by 1,2) using(ticker,yr)
        order by ticker,yr""").write_csv(str(out/'finsaber_alias_overlap.csv'),header=True)
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
