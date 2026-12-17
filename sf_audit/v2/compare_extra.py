"""Read-only comparisons. Never turn a witness quote into an order or a substitute return.
python compare_extra.py SCREENED.parquet ARKMD.zip POOKSOFT.zip OUT [--private DIR]
The optional privately obtained annual raw klines are never required for the public run.
"""
import argparse,hashlib,io,zipfile,sys,re
from pathlib import Path
import pandas as pd, numpy as np, duckdb
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from third_check import get
from panel import digest
REV='6ae7c9b04dc8b98612d1ee9594baa64362b4ade1'
def prepare(db,f):
    db.execute("set threads=3")
    db.execute("set memory_limit='4GB'")
    db.read_parquet(str(f)).create_view('scr')
    assert db.execute("select count(*), countif(not price_pass),max(date) from scr").fetchone()[:2]==(3401909,180)
    db.execute("""create temp table cal as select distinct date, dense_rank() over(order by date) sid from scr""")
    db.execute("""create temp table bars as
    with x as (select ticker,security_id,date,sid,close,volume,adj_close,source,
    lag(sid) over w as prior,lag(close) over w c0,lag(adj_close) over w a0
    from scr join cal using(date) where price_pass window w as(partition by security_id order by sid))
    select *,case when sid=prior+1 then 10000*(close/c0-1) end raw_bps,
    case when sid=prior+1 then 10000*(adj_close/a0-1) end ret_bps from x""")
def stooq(db,zpath):
    # A frozen secondary history. Suffixes denoting dead issues are never stripped here.
    names={x[0] for x in db.sql('select distinct ticker from bars').fetchall()}
    assert digest(zpath)=='83d707cebc19705353550665e1a6ada7861f01545110e7458c1ca574336b4298'
    with zipfile.ZipFile(zpath) as z:
        parts=[]
        for k in z.namelist():
            f=k.split('/')[-1].upper()
            if not k.startswith('stooq-'+REV+'/d_us_txt/data/daily/us/') or not f.endswith('.US.TXT'):continue
            n=f[:-7]
            if n not in names or z.getinfo(k).file_size>6000000:continue
            v=pd.read_csv(io.BytesIO(z.read(k)),usecols=['<TICKER>','<DATE>','<CLOSE>','<VOL>'])
            if not (v['<TICKER>']==n+'.US').all():continue
            v=v.loc[v['<DATE>']>=20000103,['<DATE>','<CLOSE>','<VOL>']].copy()
            v.columns=['dt','px','vol'];v['ticker']=n;parts.append(v)
    st=pd.concat(parts,ignore_index=True)
    assert not st.duplicated(['dt','ticker']).any()
    db.register('st0',st)
    db.execute("""create temp table st as select ticker,strptime(dt::varchar,'%Y%m%d')::date as date,
     TRY_CAST(px as double) px,TRY_CAST(vol as double) vol from st0""")
    db.unregister('st0')
def adjacent(db,table):
    # Require a real previous trading session in both inputs. No forward filling.
    db.execute(f"""create temp table candidates as
    with a as (select b.*,s.px,s.vol,lag(sid) over w as last_id,lag(px) over w as y0
      from bars b join {table} s using(date,ticker)
      where px>0 and isfinite(px) window w as(partition by security_id order by sid))
    select ticker,date,security_id,volume,source,raw_bps,ret_bps,close,px,vol,10000*(px/y0-1) other_bps
    from a where sid=last_id+1 and ret_bps is not null""")
def save(df,path):
    df.to_csv(path,index=False,float_format='%.8f')
def history(db,out,av):
    stooq_comp="""create temp table accepted as with a as (select *,abs(ret_bps-other_bps) gap,
        year(date) yr from candidates),
        q as (select security_id,yr,count(*) n,avg((gap<25)::int) consistency
           from a group by 1,2)
        select * from a join q using(security_id,yr)"""
    adjacent(db,'st')
    db.execute(stooq_comp)
    # This is a retrospective diagnostic filter, never a point-in-time membership rule.
    db.execute('create view matched as select * from accepted where n>=20 and consistency>=0.90')
    report=db.sql("""select yr,count(distinct security_id) issues,count(*) pairs,
      countif(volume is null and vol>0) missing_volume_with_print,median(gap) median_bp,quantile_cont(gap,.99) p99_bp,
      countif(gap>10) over10bp,countif(gap>100) over100bp
      from matched group by 1 order by 1""").df()
    save(report,out/'stooq_years.csv')
    save(db.sql("""select security_id,yr,n,consistency from accepted where n<20 or consistency<0.90
        group by all order by 1,2""").df(),out/'stooq_unmatched.csv')
    save(db.sql("""select date,ticker,ret_bps,raw_bps,other_bps,gap from matched where gap>100 order by date,ticker""").df(),out/'stooq_flags.csv')
    print('STOOQ',report[['pairs','over10bp','over100bp','missing_volume_with_print']].sum().to_dict())
    get(db,av)
    # Check mismatches against the earlier archive first, independently of any third vote.
    flags=pd.read_csv(ROOT/'results'/'total_return_exceptions.csv',parse_dates=['date']).query('abs_bp>100')
    assert len(flags)==3135
    db.register('avflags',flags)
    v=db.sql("""with w as (select t.ticker,t.date,sid,c2,adj2,lag(sid) over win as tp,lag(adj2) over win a0
        from third t join cal using(date) window win as(partition by t.ticker order by sid)),
      au as (select w.*,if(sid=tp+1,(adj2/a0-1)*10000,null) av2 from w)
        select f.date,f.ticker,f.ours_bp,f.av_bp,au.av2,f.div2,f.split2,m.other_bps,m.gap,
        m.consistency,m.n,abs(m.other_bps-f.av_bp) to_av,abs(b.ret_bps-f.av_bp) to_old,
        abs(b.close-au.c2) old_cash_diff,abs(a.close-au.c2) current_cash_diff,
        abs(a.ret_bps-f.ours_bp) reproduction_gap
        from avflags f left join matched m using(ticker,date) left join au using(ticker,date)
        left join bars a on a.ticker=f.ticker and a.date=f.date
        left join bars b on b.ticker=f.ticker||'-201601' and b.date=f.date and f.ticker='CB'
        order by f.date,f.ticker""").df()
    assert len(v)==3135 and v[['reproduction_gap','av2']].notna().all().all()
    assert v.reproduction_gap.max()<.00001 and abs(v.av2-v.av_bp).max()<.00001
    cases=[(v.to_old<=5)&(v.old_cash_diff<=.011)&(v.current_cash_diff>.011),
            v.gap<=5,v.to_av<=5,v.gap.isna()]
    v['vote']=np.select(cases,['OTHER_ISSUE_CB','NEAR_PANEL','NEAR_AV','NO_COMPARABLE'],default='REVIEW')
    save(v.drop(columns=['av2','reproduction_gap']),out/'av_recheck.csv')
    print('OLD',v.groupby('vote').size().to_dict())
    y=db.sql("""select strftime(a.date,'%Y-%m') ym,count(*) n,
        countif(abs(b.close-c2)<=.011) old_matches,countif(abs(a.close-c2)<=.011) ace_matches
        from bars a join third using(date,ticker) left join bars b on b.date=a.date and b.ticker='CB-201601'
        where a.ticker='CB' and a.date<'2016-02-01' group by 1 order by 1""").df()
    save(y,out/'cb_overlap.csv')
def private(db,directory,out):
    # AP kline is raw. Compare price changes only on non-action sessions.
    for t in ['ciks','splits','dividends','index_members']:
        db.read_parquet(str(directory/(t+'-us.parquet'))).create_view(t)
    paths=[str(directory/('kline-1d-us-%d.parquet'%y)) for y in range(2016,2027)]
    db.read_parquet(paths).create_view('external')
    db.read_csv(str(ROOT/'v2/aliases.csv'),header=True).create_view("alias_map")
    # Symbol correspondence is restricted to the matching membership episode.
    # These are comparisons, never a license to splice the two issues.
    db.execute("""create temp table idx as
      select date,symbol, regexp_replace(symbol,'-[0-9]{6}$','') root
      from cal join index_members m on date>=m.start and date<coalesce(m."end",date '2099-01-01')
      where "index"='sp500'""")
    db.execute("""create temp table align as with req as (
        select date, ticker, other, regexp_replace(ticker,'-[0-9]{6}$','') root
        from scr s left join alias_map a on s.ticker=a.panel and s.date>=a.from_inclusive and s.date<a.until_exclusive
        where date>='2016-01-04'),
      vec as (select r.*,i.symbol as symbol from req r left join idx i on r.date=i.date and r.root=i.root
       qualify row_number() over (partition by r.date,r.ticker order by (i.symbol=r.ticker) desc,i.symbol)=1)
      select date,ticker,coalesce(other,symbol,root) symbol from vec""")
    assert db.sql("select count(*)-count(distinct (date,symbol)) from align").fetchone()[0]==0
    db.execute("""create temp table ap as select ticker,a.date,e.close px,e.volume vol
        from external e join align a on e.coin=a.symbol and datetime::date=a.date
        where e.close>0 and e.volume>0 and trade_count>0""")
    assert db.sql('select count(*)-count(distinct (date,ticker)) from ap').fetchone()[0]==0
    adjacent(db,'ap')
    db.execute("""create temp table check_ap as with j as
     (select b.*,abs(raw_bps-other_bps) err,year(date) yr,a.symbol,cik from candidates b join align a using(ticker,date)
       left join ciks c on a.symbol=c.symbol and date>=c."from" and date<=c."to"
       anti join splits s on a.symbol=s.symbol and b.date=s.date
       anti join dividends d on a.symbol=d.symbol and b.date=d.date
       where abs(raw_bps-ret_bps)<1),
       q as (select security_id,yr,count(*) n,avg((err<=10)::int) aligned
             from j group by 1,2)
       select * from j join q using(security_id,yr)""")
    assert db.sql("select count(*)-count(distinct (ticker,date)) from check_ap").fetchone()[0]==0
    db.execute("""create view valid_ap as select * from check_ap where aligned>=.95 and n>=20""")
    save(db.sql("""select yr,count(*) pairs,countif(err>100) over100bp,countif(err>10) over10bp from check_ap group by yr order by yr""").df(),out/"unfiltered.csv")
    save(db.sql("""select date,ticker,err,raw_bps,other_bps from check_ap where err>100 order by 1,2""").df(),out/"all_flags.csv")
    # External membership source has a different date convention on some removals. Report both.
    mem=db.sql("""select date,ticker,coalesce(x.symbol,y.symbol) symbol,case when x.ticker is null then 'AP_ONLY'
       else 'PANEL_ONLY' end side from align x full join idx y using(date,symbol)
       where x.ticker is null or y.symbol is null order by 1,3""").df()
    save(mem,out/'membership.csv')
    print("Membership",mem.groupby('side').size().to_dict())
    rpt=db.sql("""select yr,count(distinct ticker) tickers,count(*) pairs,countif(cik is not null) has_cik,
      countif(volume is null) vol_missing,countif(volume is null and err<1 and abs(px-close)<0.011) vol_match,
      median(err) median_bp,quantile_cont(err,.99) p99_bp,countif(err>1) over1bp,
      countif(err>10) over10bp,countif(err>100) over100bp from valid_ap group by 1 order by 1""").df()
    save(rpt,out/'recent.csv')
    save(db.sql("""select date,ticker,err,raw_bps,other_bps from valid_ap where err>10 order by err desc""").df(),out/'recent_flags.csv')
    save(db.sql("""select ticker,yr,n,aligned from check_ap where n<20 or aligned<.95 group by all order by 1,2""").df(),out/'excluded.csv')
    save(db.sql("""select ticker,date,close,px,vol,cik from valid_ap where volume is null and err<1 and abs(px-close)<.011 order by 1,2""").df(),out/'volume_candidates.csv')
    print('AP',rpt.sum(numeric_only=True).to_dict())
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('screen','stooq','alpha','out'):p.add_argument(n,type=Path)
    p.add_argument('--private',type=Path);a=p.parse_args();a.out.mkdir(exist_ok=True)
    with duckdb.connect() as db:
        prepare(db,a.screen)
        if a.private:private(db,a.private,a.out)
        else:stooq(db,a.stooq);history(db,a.out,a.alpha)
