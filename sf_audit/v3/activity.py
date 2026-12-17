"""Archive cross-checks. No replacement of provider volume. Run in a temporary directory.
activity.py v2_panel info.zip cmu_evidence.parquet outdir
InfoChimps -> https://github.com/Aleph-Omega/stockex-usa @33d7766f61b9e46f32fb416387d3968518a6ed6e
"""
from pathlib import Path
import duckdb,sys,zipfile,hashlib,re
def run(panel,archive,cmu,d):
 d.mkdir(exist_ok=True)
 c=duckdb.connect();c.execute("set threads=4;set memory_limit='3GB'")
 def q(s):return c.sql(s)
 c.read_parquet(str(panel)).create_view("m")
 c.read_parquet(str(cmu)).create_view("cm")
 if not (d/'info.parquet').exists():
  with archive.open('rb') as f:
   if hashlib.file_digest(f,'sha256').hexdigest()!='e2b1de52376f2aaa523eb9b5caf3c2268ed0685bc6c7395a54c6a110b947bd2e':raise ValueError('archive')
  with zipfile.ZipFile(archive) as z, (d/'info.csv').open('wb') as out:
   out.write(b'ex,sym,date,op,hi,lo,cl,qty,adj\n')
   for k in z.namelist():
    if re.search(r'/(AMEX|NYSE)_daily_prices_[A-Z]\.csv$',k):
     for r in z.read(k).splitlines():
      if b',1999-' in r or b',20' in r and b'-' in r[:22]:out.write(r+b'\n')
  c.read_csv(str(d/'info.csv')).filter("date>='1999-01-01'").write_parquet(str(d/'info.parquet'),compression='zstd')
 c.read_parquet(str(d/'info.parquet')).create_view("x")
 # One-to-one price and symbol alignment within a security episode, on NYSE only.
 q("""create temp table j as select m.date,m.ticker,m.security_id,x.sym,m.close,m.volume,x.cl,x.qty::double qty,x.op,x.lo,x.hi,
 abs(m.close-x.cl)<=.005001 ok,year(m.date) yr from m join x on m.date=x.date and split_part(m.ticker,'-',1)=x.sym 
 where ex='NYSE' and m.price_pass and m.ticker similar to '[A-Z]+-[0-9]{6}'""")
 if q("select count(*)-count(distinct (ticker,date)) from j").fetchone()[0]:raise ValueError('keys')
 q("""create temp table overlap as select ticker,security_id,sym,yr,count(*) n,sum(ok)::int matched,min(date) first_day,max(date) last_day
 from j group by all having n>=60 and matched/n>=.98""")
 q('select * from overlap order by ticker,yr').write_csv(str(d/'info_overlap.csv'),header=True)
 q("""create temp table accepted as 
 select date,ticker,security_id,archive_symbol,'CMU' archive_source,archive_close,archive_volume,volume_basis from cm where accepted
 union all
 select j.date,j.ticker,j.security_id,j.sym,'INFOCHIMPS_NYSE',j.cl,j.qty,'SOURCE_UNITS' from j join overlap using(ticker,security_id,sym,yr)
 anti join (select * from cm where accepted) using(ticker,security_id,date)
 where volume is null and ok and qty>0 and floor(qty)=qty and lo>0 and lo<=least(op,cl) and greatest(op,cl)<=hi and op>0 and hi>0""")
 q("select * from accepted order by security_id,date").write_parquet(str(d/'activity.parquet'),compression='zstd')
 print(q("select archive_source,count(*),countif(volume is null),countif(not price_pass),count(distinct ticker) from accepted join m using(ticker,date,security_id) group by 1").fetchall())
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
