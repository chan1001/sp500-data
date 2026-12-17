"""Investigate large daily return disagreements on held securities and all archived outliers."""
from pathlib import Path
from zipfile import ZipFile
import sys,io,argparse,hashlib
import duckdb,pandas as pd,numpy as np
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
E=HERE/'evidence'
sys.path.insert(0,str(BASE))
from panel import FRESH,digest
def load_av(f,syms):
    out={}
    manifest=pd.read_csv(BASE/'archive_manifest.csv').set_index('ticker')
    with ZipFile(f) as z:
        for n in sorted(syms):
            names=[k for k in z.namelist() if k.endswith('/DA-'+n+'-T-2021-04-21.csv')]
            if len(names)!=1:continue
            raw=z.read(names[0])
            assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==manifest.loc[n].git_sha1
            a=pd.read_csv(io.BytesIO(raw),index_col='timestamp')
            assert a.index.is_unique
            out[n]=a
    return out
def run(latest,av,private):
    assert digest(latest)==FRESH
    st=pd.read_csv(E/'stooq_flags.csv')
    pri=pd.read_csv(E/'av_recheck.csv')
    held=pd.read_csv(E/'held_flags.csv')
    with duckdb.connect() as db:
        db.read_parquet(str(latest)).create_view('p')
        db.register('s',st)
        a=db.sql("""with d as (select date::date d,lag(date) over(order by date) prev from p where ticker='SPY')
          select s.*,prev::date::varchar prev,p.dividends,p.stock_splits from s join p on s.ticker=p.ticker
          and s.date::date=p.date join d on p.date=d.d order by s.date,s.ticker""").df()
        if private:
            z=pd.read_csv(private/'all_flags.csv')
            db.register('ap',z)
            b=db.sql("""with d as (select date,lag(date) over(order by date) prev from p where ticker='SPY')
              select ap.*,prev::date::varchar prev from ap join d on ap.date::date=d.date order by 1,2""").df()
    sym=set(a.ticker)
    if private:sym|=set(b.ticker)
    avd=load_av(av,sym)
    def dayret(t):
        if t.ticker not in avd:return np.nan
        df=avd[t.ticker]
        if t.date not in df.index or t.prev not in df.index:return np.nan
        return 10000*(df.at[t.date,'close']/df.at[t.prev,'close']*df.at[t.date,'split_coefficient']-1)
    a['av_price_bp']=[dayret(t) for t in a.itertuples()]
    a['price_gap']=abs(a.raw_bps-a.other_bps)
    a['av_gap']=abs(a.raw_bps-a.av_price_bp)
    a['evidence']=np.select([a.price_gap<=5,a.av_gap<=5,abs(a.other_bps-a.av_price_bp)<=5,
        (a.stock_splits>0)&(a.stock_splits!=1)],['NEAR_PANEL_PRICE','AV_NEAR_PANEL_PRICE','AV_NEAR_STOOQ','CHECK_SPLIT'],default='REVIEW')
    a.to_csv(E/'stooq_review.csv',index=False,float_format='%.6f')
    print(a.groupby('evidence').size().to_dict())
    st_held=a.merge(held.query('source=="STOOQ"').groupby(['ticker','date']).size().rename('hits').reset_index(),on=['date','ticker'])
    detail={'AIG':'warrants / allocation basis not a realized sale','FHN':'stock dividend','BBWI':'VSCO spin','DECK':'6-to-1 split'}
    st_held['treatment']=[detail.get(t.ticker,'cash dividend' if t.dividends>0 else 'compare adjacent daily prices') for t in st_held.itertuples()]
    st_held.to_csv(E/'stooq_held.csv',index=False)
    v=pri.merge(held.query('source=="AV"').groupby(['ticker','date']).size().rename('hits').reset_index(),on=['date','ticker'])
    old=pd.read_csv(BASE/'results/held_witness.csv')
    v=v.merge(old[['ticker','date','absolute_gap_vs_panel_price_bp']],how='left',on=['ticker','date'],validate='one_to_one')
    v['checker_gap_bp']=v.absolute_gap_vs_panel_price_bp.fillna(v.gap)
    assert v.checker_gap_bp.notna().all() and v.checker_gap_bp.max()<2
    v.to_csv(E/'av_held.csv',index=False)
    if private:
        b['av_price_bp']=[dayret(t) for t in b.itertuples()]
        b['vote']=np.select([abs(b.raw_bps-b.av_price_bp)<=5,abs(b.other_bps-b.av_price_bp)<=5,b.av_price_bp.isna()],
            ['NEAR_PANEL','NEAR_AP','NO_MATCH'],default='REVIEW')
        b.to_csv(private/'triage.csv',index=False)
        print(b.vote.value_counts())
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('latest',type=Path);p.add_argument('av',type=Path);p.add_argument('--private',type=Path)
    a=p.parse_args();run(a.latest,a.av,a.private)
