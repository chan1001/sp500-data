"""Extract secondary observations from public FINSABER daily CSV.
Dataset https://huggingface.co/datasets/finsaber-team/FINSABER-reproduce
Commit ba3a6907a29027b1f40da3381f3bc834e08e99a6
File data/price/all_sp500_prices_2000_2024_delisted_include.csv

Usage: python finsaber.py v2_panel daily_csv outdir prior_activity.parquet wyeth_activity.parquet
Each admitted row is a retrospective volume observation in source units.
A symbol is treated as an archive label, not proof of a point-in-time ticker.
No price or primary volume overwrites. No propensity or fill estimates.
"""
from pathlib import Path
import duckdb,hashlib,sys
def run(panel,daily,out,*prior):
    out.mkdir(exist_ok=True,parents=True)
    with daily.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!='f67e3972dceefbbdf6c17b84b30957a7b83518401955fff8ae0bc4ae206fa83f':
            raise ValueError('FINSABER CSV hash mismatch')
    c=duckdb.connect()
    q=c.sql
    q("set threads=4")
    q("set memory_limit='2GB'")
    c.read_parquet(str(panel)).create_view('m')
    c.read_csv(str(daily),header=True).create_view('datafile')
    q('create temp table f as select * from datafile')
    if q('select count(*)-count(distinct (date,symbol)) from f').fetchone()[0]:
        raise ValueError('FINSABER duplicate key')
    if prior:
        c.read_parquet([str(p) for p in prior]).create_view('prior')
    else:q('create view prior as select date,security_id from m where false')
    q("""create temp table j as
         select m.ticker, m.security_id, m.date, f.symbol archive_symbol, m.close,
                f.close archive_close, f.volume archive_volume, f.open op, f.high hi, f.low lo,
                year(m.date) yr, abs(m.close-f.close)<=.005001 ok
         from m join f on m.date=f.date and split_part(m.ticker,'-',1)=f.symbol
         where m.price_pass and m.volume is null and m.ticker similar to '[A-Z]+-[0-9]{6}'""")
    if q('select count(*)-count(distinct (date,security_id)) from j').fetchone()[0]:
        raise ValueError('Multiple archive rows per issue-day')
    q("""create temp table overlap as select ticker,security_id,archive_symbol,yr,
        min(date) first_day,max(date) last_day,count(*) n,sum(ok)::int matched,
        count(distinct close) filter (where ok) matched_levels,
        n>=60 and matched/n>=.98 and matched_levels>=20 admitted from j group by all""")
    q('select * from overlap order by ticker,yr').write_csv(str(out/'finsaber_overlap.csv'),header=True)
    q("""create temp table accepted as select j.date, j.ticker, j.security_id,j.archive_symbol,
           'FINSABER' archive_source,j.archive_close::double archive_close,
           j.archive_volume::double archive_volume,'SOURCE_UNITS' volume_basis
         from j join overlap using(ticker,security_id,archive_symbol,yr)
         anti join prior using(security_id,date)
         where admitted and ok and archive_volume>0 and floor(archive_volume)=archive_volume and lo>0
           and hi>0 and lo<=least(op,archive_close) and greatest(op,archive_close)<=hi and op>0""")
    q("select * from accepted order by security_id,date").write_parquet(str(out/'finsaber_activity.parquet'),compression='zstd')
    q("""select year(date) yr,count(*) rows_added,count(distinct security_id) issues
         from accepted group by 1 order by 1""").write_csv(str(out/'finsaber_summary.csv'),header=True)
    print(q('select count(*),count(distinct security_id),min(date),max(date) from accepted').fetchall())
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
