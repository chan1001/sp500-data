"""Wyeth US unadjusted prices and volume, provided by Bloomberg LP and made public by Pfizer.
Inputs: v2_panel wyeth.pdf output_folder [prior_activity.parquet]. Requires pdftotext (Poppler) and DuckDB.
Source https://www.pfizer.com/sites/default/files/investors/wyeth_hsp_un_adjusted_for_stock_splits.pdf
"""
from pathlib import Path
import datetime, decimal, duckdb, hashlib, re, subprocess, sys

def run(panel,pdf,out,activity=None):
    out.mkdir(exist_ok=True,parents=True)
    if hashlib.sha256(pdf.read_bytes()).hexdigest()!='e3ca23fb5ab2635a02c2660d7ab6462c7e8084183987d089b3ae957d98050b78':
        raise ValueError('Unexpected Wyeth PDF hash')
    pages=subprocess.check_output(['pdftotext','-layout',str(pdf),'-']).decode().split('\f')
    if 'WYETH (WYE US) HISTORICAL PRICE INFORMATION - UNADJUSTED FOR SPLITS' not in pages[0]:
        raise ValueError('Wyeth column heading missing')
    data=[]
    for p,raw in enumerate(pages,1):
        for line in raw.splitlines():
            a=line.strip().split()
            if len(a)!=6 or not re.fullmatch(r'\d{1,2}/\d{1,2}/20[0-9]{2}',a[0]):continue
            if not all(re.fullmatch(r'\d+\.\d{2}',v) for v in a[1:5]):continue
            if not re.fullmatch(r'\d{1,3}(,\d{3})*',a[5]):continue
            day=datetime.datetime.strptime(a[0],'%m/%d/%Y').date()
            data.append((day,*[decimal.Decimal(s) for s in a[1:5]],int(a[5].replace(',','')),p))
    c=duckdb.connect()
    c.execute('create table w(date date,o decimal(10,2),h decimal(10,2),l decimal(10,2),cl decimal(10,2),qty bigint,pdf_page int)')
    c.executemany('insert into w values(?,?,?,?,?,?,?)',data)
    if c.sql('select count(*)-count(distinct date) from w').fetchone()[0]:raise ValueError('Duplicate day')
    c.read_parquet(str(panel)).create_view('m')
    if activity:
        c.read_parquet(str(activity)).create_view('a')
    else:
        c.execute("create view a as select date,security_id from m where false")
    c.execute("""create temp table j as select m.date, ticker, security_id, m.close, m.volume,price_pass,
         w.o,w.h,w.l,w.cl,w.qty,w.pdf_page, year(m.date) yr, abs(w.cl-m.close)<=.005001 ok
         from m left join w using (date)
         where m.ticker='WYE-200910' and m.security_id='WYE-200910'""")
    c.execute("""create temp table overlap as select yr,count(*) n,count(qty) n_archive,sum(ok)::int matched
                 from j group by all""")
    c.sql('select * from overlap order by yr').write_csv(str(out/'wyeth_overlap.csv'),header=True)
    c.execute("""create temp table accepted as select j.date,j.ticker,j.security_id,'WYE' archive_symbol,
        'PFIZER_WYE' archive_source,j.cl::double archive_close,j.qty::double archive_volume,'SOURCE_UNITS' volume_basis
        from j join overlap using (yr) anti join a using (security_id,date)
        where n>=60 and matched/n>=0.98 and ok and j.volume is null and j.price_pass and qty>0
        and j.l>0 and j.l<=least(j.o,j.cl) and greatest(j.o,j.cl)<=j.h""")
    c.sql('select * from accepted order by date').write_parquet(str(out/'wyeth_activity.parquet'),compression='zstd')
    c.sql("""select j.date,j.ticker,j.close,j.o,j.h,j.l,j.cl,j.qty,j.pdf_page from j
           where j.date in ('2009-06-01','2009-06-19') order by date""").write_csv(str(out/'wyeth_targets.csv'),header=True)
    print(c.sql('select count(*),min(date),max(date) from accepted').fetchall())
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
