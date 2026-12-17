"""Cross-check daily raw-close relatives on exactly matching sessions, never impute.
Archive symbols are survivor-biased. It is a discrepancy detector only.
"""
from pathlib import Path
import hashlib,urllib.request
import numpy as np,pandas as pd,duckdb
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'results'
REV='3b5edc4b5ee7a84750679a9e8ce2eaa868bbedb4'
URL=f'https://raw.githubusercontent.com/cacastudymarket/sp500-analysis/{REV}/all_stocks_5yr.csv'
BLOB='2a1f02e3675ad8bb6f3a8e536e15f601cfe32fbf'
def run(members,archive):
    if not archive.exists():
        with urllib.request.urlopen(URL,timeout=60) as src:
            data=src.read(29580550)
    else:data=archive.read_bytes()
    if len(data)!=29580549 or hashlib.sha1(b'blob 29580549\0'+data).hexdigest()!=BLOB:
        raise ValueError('wrong archive')
    if not archive.exists():archive.write_bytes(data)
    with duckdb.connect() as c:
        c.read_parquet(str(members)).create_view('ours')
        c.read_csv(str(archive),header=True).create_view('other_px')
        print('ARCHIVE',c.execute('select count(*),count(distinct (name,date)),min(date),max(date) from other_px').fetchone(),hashlib.sha256(data).hexdigest())
        # First compute lag on exchange sessions. Avoid comparing across missing individual rows.
        a=c.execute("""with dt as (select distinct date from ours),
        d as (select date,lag(date) over(order by date) prev from dt),
        x as (select date,replace(name,'.','-') ticker,close as other from other_px where close>0),
        joined as (select d.date,d.prev,p.ticker,p.security_id,p.close,other,
        lag(d.date) over w as pday,lag(other) over w as ext0,lag(p.close) over w as px0
        from x join d using(date) join ours p using(ticker,date) where p.price_pass
        window w as (partition by p.security_id order by d.date))
        select date,ticker,close,other,10000*(close/px0 - other/ext0) diff_bp
        from joined where pday=prev order by ticker,date""").df()
    assert not a.duplicated(['ticker','date']).any()
    a['abs_bp']=a.diff_bp.abs()
    a['date']=a.date.dt.strftime('%Y-%m-%d')
    t=[]
    for group in ['members','base','NVRED','SF']:
        if group=='members':b=a
        else:
            pos=pd.read_csv(OUT/(group+'_scenario_positions.csv')).fillna('')
            held=pos.assign(ticker=pos.securities.shift(1,fill_value='').str.split(','))[['date','ticker']].explode('ticker')
            b=a.merge(held,on=['date','ticker'],validate='one_to_one')
            ix=pd.MultiIndex.from_frame(held)
            a[group+'_held']=pd.MultiIndex.from_frame(a[['date','ticker']]).isin(ix)
        t.append([group,b.ticker.nunique(),len(b),b.date.min(),b.date.max(),b.abs_bp.median(),b.abs_bp.quantile(.99),sum(b.abs_bp>1),sum(b.abs_bp>10),sum(b.abs_bp>100),b.abs_bp.max()])
    table=pd.DataFrame(t,columns='subset labels pairs start end median_bp p99_bp over_1bp over_10bp over_100bp max_bp'.split())
    table.to_csv(OUT/'independent.csv',index=False)
    # Disclose differences, not a copy of the third-party data.
    discrep=a[(a.abs_bp>100)|((a.abs_bp>10)&a[['base_held','NVRED_held','SF_held']].any(axis=1))].drop(columns=['close','other']).sort_values('abs_bp',ascending=False)
    discrep.to_csv(OUT/'independent_flags.csv',index=False)
    print(table.to_string(index=False))
    print('FLAGGED',len(discrep),discrep.head(15).to_string(index=False))
if __name__=='__main__':
    import sys
    run(Path(sys.argv[1]),Path(sys.argv[2]))
