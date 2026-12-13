"""SLX71 fallback: issuer reporting cadence feasibility, no event returns."""
from study import *
# Keep other years for history. Same accession across entities, non-unique snapshots quarantined.
r=reg[reg.ok & reg.form.isin(['10-K','10-Q'])].copy()
r['lag']=(r.day-r.period).dt.days
r['cofile']=r.duplicated('acc',False)
r['repeated']=r.duplicated(['issuer','period','form'],False)
r['base']=~r.cofile&~r.repeated&r.lag.gt(0)&r.period.notna()
# Same-type same-issuer documents about one fiscal year apart. Strictly known earlier.
b=r[r.base][['issuer','form','period','day','acc','lag']].copy()
db.register('b',b)
p=db.sql("""select x.acc, count(*) nprev, min(y.acc) prev, min(y.lag) prevlag,min(y.day) prevday
 from b x join b y on x.issuer=y.issuer and x.form=y.form and y.day<x.day and
 datediff('day',y.period,x.period) between 350 and 380 group by x.acc""").df()
p=p[p.nprev==1]
q=match(r[r.year.between(2010,2024)]).merge(p,on='acc',how='left',validate='many_to_one')
q['pair']=q.base&q.prev.notna()
q['delta']=(q.lag-q.prevlag).where(q.pair)
q['linked']=q.pair&q.proxy_ok
q['tickerweek']=q.day.dt.dayofweek.eq(q.prevday.dt.dayofweek)
assert (q[q.pair].day>q[q.pair].prevday).all()
save(q.sort_values(['day','acc','issuer'])[['issuer','acc','form','filed','accept','changed','day','period','lag','cofile','repeated','base','prev','prevday','prevlag','delta','pair','ticker','sec_id','session','proxy_ok','linked']],'report_pairs')
summ=[]
for (y,k),a in q.groupby(['year','form']):
    z=a[a.linked]
    summ.append(dict(year=y,form=k,original=len(a),joint_rows=a.cofile.sum(),duplicate_period_rows=a.repeated.sum(),proxy=a.proxy_ok.sum(),linked=len(z),issuers=z.issuer.nunique(),median_delta=z.delta.median(),p10=z.delta.quantile(.1),p90=z.delta.quantile(.9),within_week=z.delta.abs().le(7).sum()))
save(pd.DataFrame(summ),'report_years')
# Independent denominators from historical membership on final trading day. Retrospective availability only.
pool=pd.read_csv('lab31/results/panel.csv.gz',dtype={'cik':str})
coverage=[]
for y in range(2010,2025):
    t=cal[cal.year==y][-1]
    n=db.execute('select count(distinct ticker) from mem where start<=? and ("end" is null or "end">?)',[t,t]).fetchone()[0]
    x=pool[(pool.year==y)&pool['unique']&pool.prior].copy()
    g=q[(q.year==y)&q.pair&(q.day<t)]
    for key,a in [('available',g),('event_link',g[g.linked])]:
        c=x.cik.isin(a.loc[a.form=='10-K','issuer']);d=x.cik.isin(a.loc[a.form=='10-Q','issuer'])
        coverage.append(dict(year=y,mode=key,members=n,annual_unique=len(x),K=c.sum(),Q=d.sum(),both=(c&d).sum(),either=(c|d).sum()))
cov=pd.DataFrame(coverage);save(cov,'denominators')
print(cov.groupby('mode').sum())
for k,a in q.groupby('form'):
    z=a[a.linked];print(k,len(a),a.cofile.sum(),a.repeated.sum(),a.proxy_ok.sum(),len(z),z.issuer.nunique(),z.delta.quantile([.1,.5,.9]).tolist(),z.delta.abs().le(7).mean(),z.lag.max())
