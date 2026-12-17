"""Cross-check the masked panel against a fixed Alpha Vantage snapshot.
Compare return relatives, do not copy quotations into the panel.
"""
from pathlib import Path
import io,sys,hashlib,urllib.request,zipfile
import pandas as pd,numpy as np,duckdb
from clean import ROOT
REV='19a3f02fd0751beebae28e790ed55f0c443ad59a'
URL='https://codeload.github.com/Pooksoft/PooksoftSP500EquityPriceDataSet/zip/'+REV
def get(db,dst):
    if not dst.exists():
        with urllib.request.urlopen(URL,timeout=120) as reply:
            payload=reply.read(95000000)
        if len(payload)>=95000000:raise ValueError('unexpected size')
        dst.write_bytes(payload)
    m=pd.read_csv(ROOT/'archive_manifest.csv',keep_default_na=False)
    assert len(m)==505
    frames=[];db.execute('set threads=2')
    with zipfile.ZipFile(dst) as z:
        for r in m.itertuples(index=False):
            key='PooksoftSP500EquityPriceDataSet-'+REV+'/daily_adjusted/DA-'+r.ticker+'-T-2021-04-21.csv'
            if z.getinfo(key).file_size!=r.bytes:raise ValueError(key)
            raw=z.read(key)
            git=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
            if git!=r.git_sha1:raise ValueError(key)
            if r.ticker=='BF.B' and len(raw)==18 and b'Error Message' in raw:
                print('SKIP_BAD_PAYLOAD',r.ticker,r.git_sha1)
                continue
            q=pd.read_csv(io.BytesIO(raw),usecols=['timestamp','close','adjusted_close','volume','split_coefficient','dividend_amount'])
            q['ticker']=r.ticker.replace('.','-')
            frames.append(q)
    a=pd.concat(frames,ignore_index=True)
    db.register('third_in',a)
    db.execute("""create table third as select ticker,cast("timestamp" as date) as date,close as c2,adjusted_close as adj2,
        volume as vol2,split_coefficient as split2,dividend_amount as div2 from third_in""")
    print('ALPHA_ARCHIVE',db.execute('select count(*),count(distinct(ticker,date)),min(date),max(date) from third').fetchone())
    db.unregister('third_in')
def main(px,archive):
    out=ROOT/'results'
    with duckdb.connect() as db:
        get(db,archive)
        db.read_parquet(str(px)).create_view('ours')
        print('ALPHA_ZERO',db.execute("""select ticker,count(*),countif(vol2>0),max(abs(c2/if(ticker='HWM',1.304,1)-close))
        from ours join third using(date,ticker) where status='CORROBORATED_CLOSE' group by ticker""").fetchall())
        print('ALPHA_HELD',db.execute("""select date,ticker,close,c2,vol2 from ours join third using(date,ticker) where
        ticker='BBY' and (date between '2014-07-31' and '2014-08-04' or date between '2014-10-29' and '2014-10-31')
        or ticker='OKE' and date between '2017-07-31' and '2017-08-02' order by date""").fetchall())
        # Use only adjacent sessions on the same historical issue, with positive prices.
        a=db.execute("""with dt as (select distinct date from ours),
        d as (select date,lag(date) over(order by date) prev from dt),
        q as (select o.ticker,o.date,d.prev,o.source,close,adj_close,c2,adj2,split2,div2,
        lag(o.date) over w as pday,lag(adj_close) over w as a0,lag(adj2) over w as b0,
        lag(close) over w as x0,lag(c2) over w as y0
        from ours o join d using(date) join third using(ticker,date)
        where o.price_pass and c2>0 and adj2>0 window w as (partition by o.security_id order by o.date))
        select date,ticker,source,10000*(adj_close/a0-adj2/b0) adj_bp,
        10000*(close/x0-c2/y0) raw_bp,split2,div2,10000*(adj_close/a0-1) ours_bp,10000*(adj2/b0-1) av_bp
        from q where pday=prev order by date,ticker""").df()
    assert not a.duplicated(['date','ticker']).any()
    a['date']=a.date.dt.strftime('%Y-%m-%d')
    flags=pd.read_csv(out/'independent_flags.csv')
    y=a.merge(flags,on=['date','ticker'],how='right',validate='one_to_one')
    y['classification']=np.select([y.raw_bp.isna(),y.split2!=1,y.raw_bp.abs()<=5,(y.raw_bp-y.diff_bp).abs()<=5],['NO_MATCH','SPLIT','SUPPORTS_PANEL','SUPPORTS_ARCHIVE'],default='REVIEW')
    print('TRIANGULATED',y.classification.value_counts().to_dict())
    y[['date','ticker','diff_bp','raw_bp','classification','SF_held']].to_csv(out/'triage.csv',index=False)
    print('HELD_TRIAGE',y[y.SF_held].to_string(index=False))
    totals=[];a['abs_bp']=a.adj_bp.abs()
    for label in ('members','base','NVRED','SF'):
        if label=='members':z=a
        else:
            p=pd.read_csv(out/(label+'_scenario_positions.csv')).fillna('')
            held=p.assign(ticker=p.securities.shift(1,fill_value='').str.split(','))[['date','ticker']].explode('ticker')
            z=a.merge(held,on=['date','ticker'],validate='one_to_one')
            a[label+'_held']=pd.MultiIndex.from_frame(a[['date','ticker']]).isin(pd.MultiIndex.from_frame(held))
        totals.append([label,z.date.min(),z.date.max(),z.ticker.nunique(),len(z),z.abs_bp.median(),z.abs_bp.quantile(.99),sum(z.abs_bp>1),sum(z.abs_bp>10),sum(z.abs_bp>100),z.abs_bp.max()])
    report=pd.DataFrame(totals,columns='sample first last tickers pairs median_bp p99_bp above_1bp above_10bp above_100bp max_bp'.split())
    print('THIRD_CHECK',report.to_string(index=False))
    report.to_csv(out/'total_returns.csv',index=False)
    held=a[['base_held','NVRED_held','SF_held']].any(axis=1)
    sel=a[(a.abs_bp>100)|((a.abs_bp>10)&held)].sort_values('abs_bp',ascending=False)
    print('THIRD_FLAGS',len(sel),sel[sel.SF_held].head(20).to_string(index=False))
    sel.to_csv(out/'total_return_exceptions.csv',index=False)
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
