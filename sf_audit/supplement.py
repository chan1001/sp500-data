"""Raw-source checks beyond the basket histories. Called by extract.py."""
def run(c,out,save,pack):
    import pandas as pd
    from pathlib import Path
    # Every exchange session, including the 2000-2004 warm-up. This source's point-in-time
    # member end is exclusive. Never infer a halt just from an index deletion.
    c.execute("""create table audit as
    with span as (select m.ticker,s.date,m.start,m."end" as stop from mm m join
    (select distinct date from fresh where ticker='SPY' and date between '2000-01-01' and '2026-12-15') s
    on m.start<=s.date and (m."end" is null or s.date<m."end"))
    select s.*,p.close,p.adj_close,p.volume,p.source,nt.date is not null as nt_flag,
    bad.ticker is not null as recycled,coalesce(p.adj_close>0 and isfinite(p.adj_close),false) as has_px
    from span s left join fresh p using(ticker,date) left join nt on s.ticker=nt.ticker and s.date=nt.date
    left join bad on s.ticker=bad.ticker""")
    q=c.execute("""select year(date) as yr,count(*) as n,count(distinct(ticker,date)) as distinct_n,
    countif(not has_px) as absent,countif(nt_flag or source='carried-patch') as blocked,
    countif(has_px and (nt_flag or source='carried-patch')) as priced_blocked,
    countif(has_px and volume=0) as zero_volume,countif(has_px and volume is null) as unknown_volume,
    countif(recycled) as recycled from audit group by 1 order by 1""").df()
    save(q,'years.csv')
    assert (q.n==q.distinct_n).all()
    a=c.execute("""with gaps as (select * from audit where not has_px or nt_flag or source='carried-patch' or recycled),
    prices as (select ticker,max(date) as last_px from fresh where adj_close>0 and isfinite(adj_close) and date<='2026-12-15' group by 1)
    select * from gaps left join prices using(ticker) order by ticker,date""").df()
    save(a,'all_gaps.csv')
    s=c.execute("""select ticker,date,close,adj_close,dividends,stock_splits,volume,source from fresh where
    (ticker in ('SIVB','SBNY','FRC') and date between '2023-03-07' and '2023-05-05') or
    (ticker='S-202004' and date between '2013-07-01' and '2013-07-23') or
    (ticker='WAMUQ-201203' and date between '2008-09-23' and '2008-10-06') or
    (ticker='MTLQQ-201103' and date between '2009-05-27' and '2009-06-10') or
    (ticker='SPY' and date between '2020-03-09' and '2020-03-18') or
    (ticker='SBNY' and date between '2021-12-27' and '2022-01-04') or
    (ticker='COP' and date between '2006-03-31' and '2006-04-12') or
    (ticker='LUMN' and date between '2011-03-31' and '2011-04-08') or
    (ticker='FCX' and date between '2007-03-19' and '2007-03-28') or
    (ticker='KMI' and date between '2012-05-24' and '2012-06-20') or
    (ticker='ENB' and date between '2017-02-24' and '2017-03-05') or
    (ticker='AGN' and date between '2015-03-16' and '2015-04-02') or
    (ticker='WBD' and date between '2026-09-23' and '2026-10-12') order by ticker,date""").df()
    save(s,'edge_quotes.csv')
    t=c.execute("""with r as (select ticker,date,close,adj_close,volume,source,nt_flag,
    adj_close/lag(adj_close) over (partition by ticker,start order by date)-1 as ret
    from audit) select * from r where abs(ret)>.35 or volume=0 or nt_flag order by ticker,date""").df()
    save(t,'spot_flags.csv')
    save(c.execute("select * from nt where date>='2000-01-01' order by ticker,date").df(),'notrade.csv')
    save(pd.read_csv('/tmp/db/data/exit_gaps.csv'),'exit_notes.csv')
    # Last/first observation vs database membership, including the year-end eligibility denominator.
    f=pd.read_csv(out/'formation.csv',parse_dates=['date'])
    c.register('f0',f)
    h=c.execute("""with e as (select max(date) as d from px where ticker='SPY' group by year(date),month(date)),
    b as (select d,lag(d,12) over(order by d) as den from e),
    r as (select ticker,min(date) as first_quote,max(date) as last_quote from px where adj_close>0 group by ticker)
    select f0.*,b.den,r.first_quote,r.last_quote from f0 join b on b.d=f0.date left join r using(ticker) order by date,ticker""").df()
    save(h,'denominators.csv')
    print('Exceptions by year',q.to_string(index=False))
    pack('supp',['years.csv','all_gaps.csv','edge_quotes.csv','spot_flags.csv','notrade.csv','exit_notes.csv','denominators.csv'])
