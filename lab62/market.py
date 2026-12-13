"""SLX59 retrospective quote basis and universe exclusions. No strategy NAV."""
from pathlib import Path
import json,sys,duckdb,numpy as np,pandas as pd
from pqm_signal_lab_sl04a import EXPECTED,digest
O=Path('lab62/results');D=Path(sys.argv[1])/'input/data'
db=duckdb.connect()
for key,file,tab in [('prices','prices.parquet','px'),('membership','universe/membership_intervals.parquet','mem'),('no_trade','no_trade_days.csv','nt'),('recycled','recycled_tickers.csv','rec')]:
    assert digest(D/file)==EXPECTED[key]
    (db.read_parquet if file.endswith('parquet') else db.read_csv)(str(D/file)).create_view(tab)
cal=pd.DatetimeIndex(db.sql("select date from px where ticker='SPY' order by date").df().date)
assert cal.is_unique
allrows=[];results=[]
for y in (2018,2024):
    b=pd.read_csv(O/f'candidates_{y}.csv',dtype={'issuerCik':str,'rptOwnerCik':str})
    b['target']=pd.to_datetime(b.when)
    b['first_session']=cal[cal.searchsorted(b.target,side='right')]
    b['prior_age']=(b.target-pd.to_datetime(b['last'])).dt.days
    b['id_before']=b.prior_age.between(1,365)&b.symbol_match&b.stable_pair
    b['year']=y
    b['member']=(pd.to_datetime(b.entry)<=b.first_session)&(b.exit.isna()|(b.first_session<pd.to_datetime(b.exit)))
    b['trade_date']=pd.to_datetime(b.td)
    b['rowid0']=np.arange(len(b))
    db.register('candidates',b[['ticker','trade_date','rowid0']])
    px=db.sql("""select b.rowid0,p.high,p.low,p.close,p.source,p.stock_splits,
        nt.ticker is not null as no_trade,rec.ticker is not null as recycled
        from candidates b left join px p on p.date=b.trade_date and p.ticker=b.ticker
        left join nt on nt.ticker=b.ticker and nt.date=b.trade_date left join rec on rec.ticker=b.ticker
        order by rowid0""").df()
    assert len(px)==len(b)
    b=b.merge(px,on='rowid0',validate='1:1')
    splits=db.sql("""select ticker,date,stock_splits from px where stock_splits not in (0,1) and ticker in (select ticker from candidates) order by date""").df()
    # Future splits mark incompatible units ex post only, never form a predictor.
    b['later_split']=[((splits.ticker==t)&(splits.date>d)).any() for t,d in zip(b.ticker,b.trade_date)]
    b['quote']=b.low.gt(0)&b.high.ge(b.low)&~b.no_trade&~b.recycled&b.source.ne('carried-patch')
    b['same_units_unknown']=b.later_split|~b.stock_splits.isin([0,1])
    b['in_range']=b.quote&b.transactionPricePerShare.between(b.low,b.high)
    b['quote_screen']=b.in_range&~b.same_units_unknown
    b['review']=b['private']|b.plan|b.related|b.other|b.remarks_tag.notna()|b.natureOfOwnership_tag.notna()
    b['explicit_review']=b.market&~b.review&b.id_before&b.member&b.quote_screen
    b['before_cut']=b.target<pd.Timestamp(str(y)+'-12-31')
    b['formation_possible']=b.first_session<=pd.Timestamp(str(y)+'-12-31')
    summary={k:int(b[k].sum()) for k in ['id_before','member','quote','in_range','later_split','quote_screen','review','explicit_review','before_cut','formation_possible']}
    summary.update(year=y,rows=len(b),issuer_count=b.issuerCik.nunique(),owner_count=b.rptOwnerCik.nunique(),quote_sources=b.source.value_counts().to_dict(),earliest=str(b.first_session.min()),latest=str(b.first_session.max()))
    print(summary);results.append(summary)
    allrows.append(b[['year','acc','tableRow','issuerCik','ticker','trade_date','target','first_session','prior_age','id_before','member','source','low','high','transactionPricePerShare','quote','later_split','in_range','quote_screen','review','explicit_review','before_cut','formation_possible']])
pd.concat(allrows).to_csv(O/'screen.csv',index=False)
(O/'market.json').write_text(json.dumps(results,indent=1)+'\n')
