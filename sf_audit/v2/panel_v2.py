"""A reproducible member-day overlay. All external challenges are retrospective metadata.
Run from the v2 directory with a fresh destination path, original screened panel and raw prices.
"""
from pathlib import Path
import sys,os,hashlib,duckdb
from tempfile import TemporaryDirectory
V=Path(__file__).resolve().parent
sys.path.insert(0,str(V.parent))
from panel import FRESH,digest
def build(screened,latest,output):
    if output.exists():raise FileExistsError(output)
    if digest(latest)!=FRESH:raise ValueError('expected locked December 15 snapshot')
    output.parent.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=output.parent) as folder,duckdb.connect() as db:
        db.execute("set threads=3")
        db.execute("set memory_limit='4GB'")
        db.read_parquet(str(screened)).create_view('s')
        db.read_parquet(str(latest)).create_view('p')
        for k,f in {'trf':'evidence/trf_prints.csv','ev':'entitlements.csv','a':'evidence/av_recheck.csv',
                'b':'evidence/stooq_review.csv','g':'evidence/groups.csv','baseline':'../events.csv','marks':'evidence/fund_marks.csv',
                'cases':'evidence/reconstructions.csv','missing':'evidence/unmatched_marks.csv', 'quarter':'evidence/quarter_review.csv',
                'vg':'evidence/manager_cross.csv','cc':'evidence/clearing_quarters.csv'}.items():
            db.read_csv(str(V/f),header=True).create_view(k)
        q=lambda s:db.execute(s).fetchone()
        assert q("select count(*),countif(not price_pass),countif(close is null) from s")== (3401909,180,148)
        assert q("select count(*),countif(positive_print) from trf")== (17642,17642)
        assert q("""select count(*) from s where date='2020-03-02' and ticker='IR'""")[0]==1
        assert q("""select count(*) from s where date='2020-03-02' and ticker='XEC'""")[0]==0
        # Ensure the screened keys are still bound to the frozen raw prices.
        assert q("""select count(*) from s left join p using(ticker,date) where s.close is distinct from p.close
         or s.adj_close is distinct from p.adj_close or s.volume is distinct from p.volume or s.source is distinct from p.source""")[0]==0
        db.execute("""create temp table cal as select distinct date,dense_rank() over(order by date) sid from s""")
        db.execute("""create temp view member as
         select * from s where not (date=date '2020-03-02' and ticker='IR')
         union all select ticker,date,close,adj_close,volume,source,'OBSERVED',ticker,true,close,adj_close
         from p where date=date '2020-03-02' and ticker='XEC' and close>0 and adj_close>0 and volume>0""")
        db.execute("""create temp table exits as
         select ticker,first_block from ev union all
         select ticker,block_from from baseline where ticker not in(select ticker from ev) and ticker!='S-202004'""")
        assert q("select count(*),count(distinct ticker) from exits")==(97,97)
        assert q("""select count(*) from member m join exits using(ticker)
          where m.date>=first_block and price_pass""")[0]==0
        db.execute("""create temp table core as
          select m.date,m.ticker,m.security_id,cal.sid,
          case when m.ticker='XEC' and m.date=date '2020-03-02' then 'SPDJI_20200227' else 'ORIGINAL' end membership_basis,
          m.source,m.close,m.adj_close,m.volume,
          case when m.ticker='SOV-200901' and m.date=date '2005-10-24' then 'HALTED_NO_TRADE'
           when m.ticker in ('HNZ-201306','CCU-200807') and m.status='REVIEW_ZERO_VOLUME' then 'UNCONFIRMED_ZERO'
           when m.date>=e.first_block then 'CANCELLED_OLD_ISSUE' else m.status end status,
          m.price_pass,m.eligible_close,m.signal_close,
          case when not m.price_pass then 'BLOCKED'
            when m.volume>0 then 'VENDOR_POSITIVE'
            when m.volume=0 then 'EXTERNAL_CLOSE_WITNESS'
            when trf.positive_print then 'TRF_PARTIAL_PRINT'
            else 'VOLUME_UNKNOWN' end volume_evidence,
          trf.symbol as trf_symbol,
          case when (m.ticker='S-202004' and m.date>=date '2013-07-11') then null else e.first_block end as exit_boundary_research,
          g.sector as reviewed_group,g.source as group_source,g.known_by as group_known_by,
          a.vote as av_exception,b.evidence as stooq_exception,
          cases.basis as independent_reconstruction,
          case when missing.ticker is not null then 'NO_SECTOR_OR_INDEX_LINE' else marks.status end as sec_fund_test,
          marks.filed as sec_fund_filed,
          qt.compared as manager_test, qt.manager_filed,
          vg.vg_filed,vg.vg_price,cc.reference as additional_quarter_reference,
          case when m.price_pass and m.volume is null and m.close=vg.close and qt.compared='NEAR_FUND'
              and vg.vg_near_fund and round(qt.manager_per_share,2)=round(marks.usd_per_share,2)
              and round(vg.vg_price,2)=round(marks.usd_per_share,2)
              and (cc.reference is null or cc.supported)
              then round(marks.usd_per_share,2)::double end as valuation_override
          from member m join cal using(date) left join exits e on e.ticker=m.ticker
          left join trf on trf.ticker=m.ticker and trf.date=m.date
          left join g on g.ticker=m.ticker and g.date=m.date
          left join marks on marks.ticker=m.ticker and marks.date=m.date
          left join missing on missing.ticker=m.ticker and missing.date=m.date
          left join cases on cases.ticker=m.ticker and cases.date=m.date
          left join quarter qt on qt.ticker=m.ticker and qt.date=m.date
          left join vg on vg.ticker=m.ticker and vg.date=m.date
          left join cc on cc.ticker=m.ticker and cc.date=m.date
          left join a on a.ticker=m.ticker and a.date=m.date
          left join b on b.ticker=m.ticker and b.date=m.date""")
        # Do not export future exit dates as a predictor. No lag across nonmember intervals or identity breaks.
        path=Path(folder)/'panel.parquet'
        db.execute("""create view ret as with w as (
         select *,lag(sid) over x prior_sid,lag(signal_close) over x prior_px,
           lag(valuation_override/close) over x prior_mark
         from core window x as(partition by security_id order by sid))
         select * exclude(sid,prior_sid,prior_px,prior_mark,exit_boundary_research),
          case when sid=prior_sid+1 and signal_close>0 and prior_px>0 then signal_close/prior_px-1 end as daily_total_return,
          case when sid=prior_sid+1 and signal_close>0 and prior_px>0 then
           (signal_close*coalesce(valuation_override/close,1))/(prior_px*coalesce(prior_mark,1))-1 end as valuation_return,
          (price_pass and coalesce(volume>0,false)) as positive_reported_volume,
          (independent_reconstruction is null and (coalesce(av_exception in ('NO_COMPARABLE','NEAR_AV','REVIEW'),false)
          or coalesce(stooq_exception in ('AV_NEAR_STOOQ','CHECK_SPLIT','REVIEW'),false))) as return_review
         from w""")
        db.table('ret').order('ticker,date').write_parquet(str(path),compression='zstd')
        db.read_parquet(str(path)).create_view('x')
        assert q("""select count(*),countif(price_pass),countif(volume_evidence='TRF_PARTIAL_PRINT'),
          countif(positive_reported_volume and volume is null),countif(not price_pass and (signal_close is not null or
          daily_total_return is not null or eligible_close is not null)),countif(reviewed_group is not null) from x""")==(3401909,3401729,17642,0,0,1607)
        assert q("select count(distinct (security_id,date)) from x")[0]==3401909
        assert q("select count(*) from x where group_known_by>date or (price_pass and (close<=0 or adj_close<=0 or signal_close is null))")[0]==0
        assert q("select count(*) from x where trf_symbol is not null and volume is not null")[0]==0
        assert q('''select count(sec_fund_test),countif(sec_fund_test='CORROBORATED_VALUE'),
              countif(sec_fund_test='CHECK_UNIT_OR_MARK'),count(independent_reconstruction),
              countif(sec_fund_filed<=date), countif(volume_evidence='VOLUME_UNKNOWN') from x''')==(4905,4718,182,6,0,296517)
        assert q('select countif(reviewed_group is not null and group_known_by is null) from x')[0]==0
        assert q('''select count(*) from x where (ticker,date) in (('HNZ-201306',date '2001-09-25'),('CCU-200807',date '2003-03-05'))
                 and status='UNCONFIRMED_ZERO' and not price_pass''')[0]==2
        assert q('''select count(manager_test),countif(manager_test='NEAR_PRICE'),countif(manager_filed<=date),
          count(valuation_override),countif(valuation_return is distinct from daily_total_return),
          countif(not price_pass and valuation_return is not null),count(vg_filed),countif(vg_filed<=date),
          count(additional_quarter_reference), countif(valuation_override is not null and ticker='MOLX-201312')
          from x''')==(187,174,0,12,24,0,13,0,3,0)
        # Retain each row's original adjustment factor. Neighboring changes must cancel in pairs.
        assert q('''with v as (select *,lead(valuation_return) over w vr,lead(daily_total_return) over w dr
         from x window w as (partition by security_id order by date))
         select count(*) from v where valuation_override is not null and
          abs((1+valuation_return)*(1+vr)-(1+daily_total_return)*(1+dr))<1e-12''')[0]==12
        assert q("select valuation_override from x where ticker='GTW-200710' and date='2000-09-29'")[0]==46.75
        print('STATS',q("select count(daily_total_return),countif(return_review),countif(positive_reported_volume),countif(status='HALTED_NO_TRADE') from x"))
        print(db.sql("select volume_evidence,count(*) from x group by 1").fetchall())
        if output.exists():raise FileExistsError(output)
        path.rename(output)
        print('SHA256',digest(output))
if __name__=='__main__':build(*map(Path,sys.argv[1:]))
