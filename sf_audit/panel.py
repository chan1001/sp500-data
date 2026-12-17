"""Build a separate screened Parquet member panel and a small, human-readable delta.
The overlay applies at issue-date granularity. It does not alter the raw quote tables.
Usage: python sf_audit/panel.py --db /path/to/mirror --quotes /path/to/prices.parquet --output /path/to/new.parquet
"""
from pathlib import Path
from hashlib import file_digest
import pandas as pd, duckdb, argparse
from clean import screen,ROOT
from tempfile import TemporaryDirectory

FRESH='0e01cd5b16af4eb5cd3a86b9981440e0c347a1493eeded0f2951b0b288ef84ba'
ORIG='6ef9671e9fed082d9614ffb83fe8696e3b1ce4229b4eeeeeccbba76708a7142e'
MEMBER='bcf51260bc24cba1be9fe436ee86f10867587bdb69ce251f3060d63db64354aa'
def digest(p):
    with p.open('rb') as r:return file_digest(r,'sha256').hexdigest()
def build(db,output,q=None):
    if output.exists():raise FileExistsError(output)
    output.parent.mkdir(exist_ok=True,parents=True)
    mm=db/'data/universe/membership_intervals.parquet'
    q=q or db/'data/prices.parquet'
    key=digest(q)
    if key not in (FRESH,ORIG) or digest(mm)!=MEMBER:raise ValueError('unrecognized source revision')
    until='2026-12-15' if key==FRESH else '2025-12-31'
    print('PANEL inputs',key,MEMBER,until)
    reports=[];deltas=[]
    with duckdb.connect() as cn,TemporaryDirectory(dir=output.parent) as folder:
        cn.execute('set threads=2')
        cn.read_parquet(str(q)).create_view('px')
        cn.read_parquet(str(mm)).create_view('mm')
        cn.execute("""create temporary table frame as
         with d as (select distinct date from px where ticker='SPY' and date between date '2000-01-01' and ?)
         select m.ticker,d.date,x.close,x.adj_close,x.volume,x.source from d join mm m
         on m.start<=d.date and (m."end" is null or d.date<m."end")
         left join px x on x.ticker=m.ticker and x.date=d.date""",[pd.Timestamp(until).date()])
        for yr in range(2000,int(until[:4])+1):
            raw=cn.execute("select * from frame where year(date)=? order by date,ticker",[yr]).df()
            z=screen(raw)
            z['date']=pd.to_datetime(z.date)
            assert z.loc[~z.price_pass,['eligible_close','signal_close']].isna().all().all()
            assert (z.loc[z.price_pass,['eligible_close','signal_close']]>0).all().all()
            assert not ((z.volume==0)&z.price_pass&(z.status!='CORROBORATED_CLOSE')).any()
            assert not z.duplicated(['date','security_id']).any()
            reports.append(z.groupby('status').size().rename('rows').reset_index().assign(year=yr))
            deltas.append(z.loc[~z.price_pass,['date','ticker','security_id','close','volume','source','status']])
            cn.register('staged',z)
            if yr==2000:
                cn.execute('create temp table scored as select * replace(cast(date as date) as date,cast(volume as double) as volume) from staged')
            else:cn.execute('insert into scored select * from staged')
            cn.unregister('staged')
        report=pd.concat(reports)[['year','status','rows']]
        delta=pd.concat(deltas)
        total=int(report.rows.sum())
        expected=pd.read_csv(ROOT/'checks'/'years.csv')
        assert total==expected.loc[expected.yr<=int(until[:4]),'n'].sum()
        assert len(delta)==cn.execute('select count(*) from scored where not price_pass').fetchone()[0]
        dst=Path(folder)/'scored.parquet'
        cn.table('scored').order('date,ticker').write_parquet(str(dst),compression='zstd')
        saved=cn.read_parquet(str(dst))
        assert saved.count('*').fetchone()[0]==total
        if output.exists():raise FileExistsError(output)
        dst.rename(output)
        stamp='full' if key==FRESH else 'mirror'
        report.to_csv(ROOT/'results'/('panel_'+stamp+'.csv'),index=False)
        delta.to_csv(ROOT/'results'/('delta_'+stamp+'.csv'),index=False)
        print('PANEL',stamp,total,len(delta),report.groupby('status').rows.sum().to_dict(),digest(output))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--db',required=True,type=Path)
    p.add_argument('--quotes',type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    build(a.db,a.output,a.quotes)
