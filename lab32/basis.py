import json,gzip,sys,math,duckdb
from pathlib import Path
import pandas as pd
from normalize import D
from pqm_signal_lab_sl04a import EXPECTED,digest
P=Path('lab32')
price=Path(sys.argv[1])/'input/data'
for name,file in [('prices','prices.parquet'),('no_trade','no_trade_days.csv'),('recycled','recycled_tickers.csv'),('membership','universe/membership_intervals.parquet')]:
    assert digest(price/file)==EXPECTED[name]
df=pd.read_csv('lab31/results/panel.csv.gz',dtype={'cik':str})
proof={(r['date'],r['ticker'],r['candidate']):r for r in json.load(gzip.open('lab19/results/identity_proofs.json.gz')) if r['stable'] and r['agrees'] and r['candidate']==r['prior_cik'] and 0<r['age']<=365 and r['last']<r['date']}
db=duckdb.connect()
db.read_parquet(str(price/'prices.parquet')).create_view('px')
db.read_csv(str(price/'no_trade_days.csv')).create_view('nt')
db.read_csv(str(price/'recycled_tickers.csv')).create_view('rec')
def link(r):
    def get(y):
        rows=df[(df.year==y)&(df.cik==r['cik'])]
        if len(rows)!=1:return {}
        a=rows.iloc[0]
        return proof.get((a.date,a.ticker,a.cik),{}) if a.unique and a.prior else {}
    year=D(r['date']).year
    a,b=get(year-1),get(year)
    ok=bool(a and b and a['sec_id']==b['sec_id'])
    return dict(id_pair=ok,sec_id=b.get('sec_id'),last_obs=b.get('last'),prev_obs=a.get('last'),prev_id=a.get('sec_id'))
def prices(r):
    t,d=r['ticker'],r['date']
    z=db.execute("""select p.date,p.close,p.source,p.stock_splits from px p left join nt using(ticker,date) left join rec using(ticker)
    where p.ticker=? and p.date<=?::date and (p.date=?::date or p.stock_splits not in (0,1))
    and p.close>0 and isfinite(p.close) and p.source!='carried-patch' and nt.date is null and rec.ticker is null order by 1""",[t,d,d]).fetchall()
    assert all(x[0].date()<=D(d) for x in z)
    splits=[(str(x[0].date()),x[3]) for x in z if x[3] not in (None,0,1)]
    now=z[-1] if z and z[-1][0].date()==D(d) else None
    return dict(close=now[1] if now else None,source=now[2] if now else None,splits=splits)
