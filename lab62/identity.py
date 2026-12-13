"""Coverage audit only. Year-end pools never form event-date decisions."""
import sys,duckdb,hashlib,pandas as pd,json,gzip
from pathlib import Path
from pqm_signal_lab_sl04a import digest,EXPECTED
P=Path('lab62/results');P.mkdir(exist_ok=True)
D=Path(sys.argv[1])/'input/data';db=duckdb.connect()
for key,file,tab in [('prices','prices.parquet','px'),('membership','universe/membership_intervals.parquet','mem'),('no_trade','no_trade_days.csv','nt'),('recycled','recycled_tickers.csv','rec')]:
    assert digest(D/file)==EXPECTED[key]
    (db.read_parquet if file.endswith('parquet') else db.read_csv)(str(D/file)).create_view(tab)
p=pd.read_csv('lab31/results/panel.csv.gz',dtype={'cik':str})
proof={(r['date'],r['ticker'],r['candidate']):r for r in json.load(gzip.open('lab19/results/identity_proofs.json.gz')) if r['stable'] and r['agrees'] and r['candidate']==r['prior_cik'] and 0<r['age']<=365 and r['last']<r['date']}
rows=[]
for y in [2018,2024]:
    a=p[p.year==y];u=p[p.year==y-1]
    members=db.sql(f"""select ticker,start,"end" as until_date from mem where start<='{y}-12-31' and ("end" is null or "end">'{y}-10-01')""").df()
    for t in sorted(set(members.ticker)|set(a.ticker)):
        r=a[a.ticker==t];d=members[members.ticker==t]
        row=dict(year=y,ticker=t,annual_pool=len(r)==1,member_intervals=len(d),entry=d.start.min(),exit=d.until_date.max() if d.until_date.notna().all() else None,proxy=False,stable_pair=False)
        rows.append(row)
        if len(r)!=1:continue
        b=r.iloc[0];s=proof.get((b.date,t,b.cik));row.update(cik=b.cik,prior=b.prior,unique=b['unique'])
        if not (s and b.prior and b['unique']):continue
        v=u[(u.cik==b.cik)&u.prior&u.unique]
        prev=proof.get((v.date.iat[0],v.ticker.iat[0],b.cik)) if len(v)==1 else None
        row.update(proxy=True,sec_id=s['sec_id'],last=s['last'],stable_pair=bool(prev and prev['sec_id']==s['sec_id']))
z=pd.DataFrame(rows)
assert not z[z.proxy].duplicated(['year','cik']).any()
z.to_csv(P/'identity.csv',index=False)
print(z.groupby('year')[['annual_pool','proxy','stable_pair']].sum())
print(z.groupby('year').size())
