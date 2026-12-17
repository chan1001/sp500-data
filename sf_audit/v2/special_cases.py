"""Auditable arithmetic for exceptional observations. See references.csv for each witness."""
from pathlib import Path
from decimal import Decimal as D
import csv,sys,hashlib,gzip
import pandas as pd, duckdb
V=Path(__file__).resolve().parent
E=V/'evidence'
def compute():
    a=pd.read_csv(E/'av_recheck.csv').set_index(['date','ticker'])
    b=pd.read_csv(E/'stooq_held.csv').set_index(['date','ticker'])
    rows=[]
    for d,n,old,p,np,s,ns,other in [
        ('2015-07-02','NI',45.45,16.99,1,30.34,1,'CPGX'),
        ('2011-12-21','EXPE',28.55,27.89,.5,27.67,.5,'TRIP'),
        ('2021-08-03','BBWI',79.92,66,1,58.23,1/3,'VSCO')]:
        econ=10000*((np*p+s*ns)/old-1)
        stored=(a.loc[(d,n),'ours_bp'] if n!='BBWI' else b.loc[(d,n),'ret_bps'])
        assert abs(stored-econ)<.01
        rows.append([d,n,old,p,np,other,s,ns,stored,econ,abs(stored-econ),'SPIN_PACKAGE'])
    for d,n,factor in [('2024-09-17','DECK',6),('2009-09-09','FHN',1.0159)]:
        obs=b.loc[(d,n)]
        econ=(1e4+obs.other_bps)*factor-1e4
        assert abs(econ-obs.ret_bps)<1.25
        rows.append([d,n,None,None,factor,None,None,None,obs.ret_bps,econ,abs(obs.ret_bps-econ),'SPLIT_FACTOR'])
    obs=b.loc[('2006-12-11','ATI')]
    # The following day's published change implies the disputed close. The preceding
    # session is compared against the high for the quarter, not a second daily tape.
    p=float(D('89.77')+D('7.90'))
    result=(p/98.20-1)*10000
    assert abs(result-obs.ret_bps)<.002
    rows.append(['2006-12-11','ATI',98.2,p,1,None,None,None,obs.ret_bps,result,abs(obs.ret_bps-result),'CLOSE_FROM_NEXT_DAY_NEWS'])
    return pd.DataFrame(rows,columns='date ticker previous parent_close parent_ratio child child_close child_ratio panel_bp reconstructed_bp residual_bp basis'.split())
def spy(minute,options):
    for p,h in [(minute,'371ed38b698322bd0119f2de34a984da524145b356c4dc8578dedc4db9406dc8'),
                (options,'b724cf4de8db83bb29a14aba501e3a77ed8f8d3db831f498544f0c557c310db6')]:
        with p.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==h
    bars={}
    with gzip.open(minute,'rt') as f:
        for line in f:
            if '2009-07-16 ' not in line:continue
            stamp,_,_,_,value,qty=next(csv.reader([line]))
            if stamp[-8:] in ('15:59:00','16:00:00'):
                assert stamp not in bars
                bars[stamp]=(float(value),int(qty))
    daily=pd.read_csv(V.parent/'results/cross_dates.csv').query('date=="2009-07-16"').iloc[0]
    prev=bars['2009-07-16 15:59:00'][0]
    after,qty=bars['2009-07-16 16:00:00']
    assert prev==94.16 and after==daily.qc_spy==94.12 and qty>0
    with duckdb.connect() as db:
        db.read_parquet(str(options)).create_view('u')
        # Indicative only. No adjustment for exercise, rates, carry or timestamp differences.
        changes=db.sql("""select c.strike,c.strike+c.bid-p.ask as indicative_low,c.strike+c.ask-p.bid as indicative_high
        from u c join u p using(symbol,strike,expiration,date)
        where c.date='2009-07-16' and c.symbol='SPY' and c.expiration='2009-07-18' and c.type='call' and p.type='put'
        and c.strike in (93,94,95) and c.ask>=c.bid and p.ask>=p.bid order by 1""").df()
    assert changes.strike.tolist()==[93,94,95]
    return changes.assign(date='2009-07-16',raw=daily.raw_spy,qc=daily.qc_spy,bar1559=prev,bar1600=after)
if __name__=='__main__':
    x=compute()
    x.to_csv(E/'reconstructions.csv',index=False,float_format='%.9f')
    if len(sys.argv)>1:spy(*map(Path,sys.argv[1:])).to_csv(E/'spy_context.csv',index=False,float_format='%.8f')
    print(x[['ticker','residual_bp']].to_string(index=False))
