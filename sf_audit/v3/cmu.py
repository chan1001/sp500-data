"""Recover retrospective trade-activity evidence from A. Pavlo's CMU archive.
Source: https://www.cs.cmu.edu/~pavlo/datasets/stocks/
Archive: https://db.cs.cmu.edu/files/data/stocks/history.tar.gz
Usage: python cmu.py V2_MEMBER_PANEL history.tar.gz NEW_OUTPUT_DIR

Do not fill the primary volume field. These are secondary historical counts
on the source's share basis, not verified consolidated volume. Audit decisions
use the full overlap and should never be historical predictors.
"""
from pathlib import Path
import tarfile, io, hashlib, sys
import pandas as pd, numpy as np, duckdb

HERE=Path(__file__).resolve().parent
ARCHIVE='0c57ced65ffc0b2f79e2d0962f09581377d3e442bbafd9fca60b6cd06cf01813'
SOURCE_COLUMNS=['date','archive_close','archive_volume','archive_open','archive_low','archive_high']

def read_source(path,mapping):
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=ARCHIVE:raise ValueError('different archive')
    frames=[]
    with tarfile.open(path,'r:gz') as tf:
        select={f'history/{s.archive_symbol}.csv':s for s in mapping.itertuples()}
        for info in tf:
            if info.name not in select:continue
            if not info.isfile() or info.size>2000000:raise ValueError(info.name)
            entry=select.pop(info.name)
            data=tf.extractfile(info).read()
            if hashlib.sha256(data).hexdigest()!=entry.csv_sha256:raise ValueError(info.name)
            if data.splitlines()[0].decode('latin1')!=entry.archive_header:raise ValueError(info.name)
            section=b'\n'.join(x for x in data.splitlines() if x[:3]==b'200')
            a=pd.read_csv(io.BytesIO(section),names=SOURCE_COLUMNS,header=None)
            a['date']=pd.to_datetime(a.date,format='%Y-%m-%d',errors='raise')
            a['archive_symbol']=entry.archive_symbol
            frames.append(a)
        if select:raise ValueError('missing security files')
    df=pd.concat(frames,ignore_index=True)
    assert not df.duplicated(['archive_symbol','date']).any()
    assert np.isfinite(df[SOURCE_COLUMNS[1:]].to_numpy()).all()
    assert (df.archive_volume%1==0).all()
    assert df.date.min()==pd.Timestamp('2000-01-03') and df.date.max()==pd.Timestamp('2006-12-29')
    return df

def run(panel,archive,out):
    ids=pd.read_csv(HERE/'cmu_map.csv',dtype=str)
    assert len(ids)==146 and all(ids[k].is_unique for k in ['security_id','ticker','archive_symbol'])
    data=read_source(archive,ids)
    with duckdb.connect() as db:
        db.execute('set threads=2')
        db.read_parquet(str(panel)).create_view('p')
        db.register('keys_src',ids)
        db.register('bars',data)
        db.execute("""create temp table eligible as
        select p.date::date as date,p.ticker,p.security_id,p.close,p.volume,p.source,
        p.status,p.price_pass,p.valuation_override,k.archive_symbol
        from p join keys_src k using(ticker,security_id)
        where p.date between '2000-01-03' and '2006-12-29'""")
        db.execute("""create temp table joined as
        select p.*,b.archive_close,b.archive_volume::bigint as archive_volume,
          b.archive_open,b.archive_low,b.archive_high,
          abs(p.close-b.archive_close)<=0.005001 as close_ok,
          b.archive_volume>0 as qty_ok,
          b.archive_low>0 and b.archive_open between b.archive_low and b.archive_high
            and b.archive_close between b.archive_low and b.archive_high as bar_ok,
          date_diff('day',lag(p.date) over(partition by p.security_id order by p.date),p.date) as gap_days
        from eligible p join bars b using(date,archive_symbol)""")
        db.execute("""create temp table metrics as
        select security_id,ticker,archive_symbol,min(date) as first_overlap,max(date) as last_overlap,
          count(*) as paired_days,countif(close_ok) as aligned_days,
          avg(close_ok::integer)::double as alignment_rate,max(gap_days) as max_gap_days,
          countif(volume>0 and qty_ok and close_ok and bar_ok) as volume_controls,
          median(archive_volume/volume) filter(where volume>0 and qty_ok and close_ok and bar_ok) as median_qty_ratio
        from joined group by 1,2,3""")
        # Restrict to continuous archive coverage. Reject an issuer on isolated
        # matches, a break in the time series or a material change of scale.
        assert db.sql("""select count(*),countif(paired_days<60 or alignment_rate<0.98
            or max_gap_days>14) from metrics""").fetchone()==(146,0)
        db.execute("""create temp table result as
        select j.date,j.ticker,j.security_id,j.archive_symbol,j.close as panel_close,
          j.volume as panel_volume,j.source as panel_source,j.status as prior_status,j.archive_close,
          j.archive_volume,j.archive_open,j.archive_low,j.archive_high,j.close_ok,j.qty_ok,j.bar_ok,
          m.paired_days,m.aligned_days,m.alignment_rate,m.max_gap_days,
          case when m.volume_controls>=100 and abs(m.median_qty_ratio-1)>0.05 then 'DIFFERENT_SHARE_SCALE'
             when m.volume_controls>=100 then 'MEDIAN_ALIGNED' else 'UNTESTED' end as volume_basis,
          case when not price_pass and j.status!='UNCONFIRMED_ZERO' then 'KEEP_BLOCKED'
             when not qty_ok then 'NO_SIZE'
             when not bar_ok then 'INCOMPLETE_BAR'
             when not close_ok and abs(valuation_override-archive_close)<=0.005001 then 'SUPPORTS_VALUATION'
             when not close_ok then 'PRICE_DIFFERENCE'
             else 'ACTIVITY_CONFIRMED' end as decision
        from joined j join metrics m using(ticker,security_id,archive_symbol)
        where j.volume is null or j.volume=0""")
        out.mkdir(exist_ok=True,parents=True)
        a=db.sql("select *,decision='ACTIVITY_CONFIRMED' as accepted from result order by date,ticker")
        a.write_parquet(str(out/'cmu_evidence.parquet'),compression='zstd')
        db.sql('select * from metrics order by ticker').df().to_csv(out/'cmu_overlap.csv',index=False,float_format='%.9f')
        db.sql("""select year(date) as year,decision,count(*) as n,count(distinct ticker) as tickers,
            countif(panel_volume is null) as prior_missing,countif(panel_volume=0) as prior_zero
            from result group by 1,2 order by 1,2""").df().to_csv(out/'cmu_summary.csv',index=False)
        db.sql("""select * from result where panel_volume=0 or
            (ticker='MOLX-201312' and date='2003-06-30') or decision='SUPPORTS_VALUATION'
            order by date,ticker""").df().to_csv(out/'cmu_special.csv',index=False)
        test(out/'cmu_evidence.parquet')
        print(db.sql('select decision,count(*) n from result group by 1 order by 1').fetchall())

def test(file):
    with duckdb.connect() as c:
        c.read_parquet(str(file)).create_view('x')
        assert c.sql("""select count(*),count(distinct(date,ticker)),countif(accepted),
          countif(accepted and panel_volume is null),countif(accepted and panel_volume=0),
          countif(accepted and (not close_ok or not qty_ok or not bar_ok or prior_status not in
              ('OBSERVED','UNCONFIRMED_ZERO','CORROBORATED_CLOSE'))) from x""").fetchone()==(177466,177466,177062,177059,3,0)
        special=[('HNZ-201306','2001-09-25',41.59,1945000,True),
                 ('CCU-200807','2003-03-05',34.71,3906600,True),
                 ('MOLX-201312','2003-06-30',27.01,639900,True),
                 ('BIIB','2006-03-07',45.51,25700,False),
                 ('GTW-200710','2000-09-29',46.75,7333800,False)]
        for ticker,date,px,qty,ok in special:
            assert c.execute("""select archive_close,archive_volume,accepted from x
                where ticker=? and date=?""",[ticker,date]).fetchall()==[(px,qty,ok)]
        assert c.sql("""select count(*) from x where accepted and volume_basis='DIFFERENT_SHARE_SCALE'""").fetchone()[0]==1
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
