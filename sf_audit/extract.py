"""Replayable public-data checks. Run from the repository root. No trading code or private inputs."""
from pathlib import Path
import hashlib, json, base64, io, zipfile, lzma
import numpy as np, pandas as pd, duckdb
from sectors import extra
from pqm_signal_lab_sl04a import load

out=Path('checks');out.mkdir(exist_ok=True)
def digest(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save_csv(x,name):
    x.to_csv(out/name,index=False)
def report(tag,obj):
    print(tag,json.dumps(obj,default=str,ensure_ascii=False))
    (out/(tag+'.json')).write_text(json.dumps(obj,default=str,ensure_ascii=False,indent=2))
D,N,P,S,M,H=load('/tmp/db')
z=np.load('frozen/panel.npz')
assert list(z['n'])==N and np.array_equal(z['d'],D.strftime('%Y-%m-%d').to_numpy(dtype=str))
assert np.array_equal(P,z['p'],equal_nan=True)
U=np.zeros_like(P,dtype=bool)
U[D.get_indexer(M.date),M.col_id]=True
assert np.array_equal(z['u'],U)
g=z['g']
sec={r.Symbol.replace('.','-'):r[2] for r in pd.read_csv('frozen/sectors.csv').itertuples(index=False)}
for group,terms in extra.items():
    for n in terms.split():sec.setdefault(n,group)
idx={n:i for i,n in enumerate(N)}
cn=duckdb.connect();cn.execute("set threads=2")
cn.execute("create view px as select * from '/tmp/db/data/prices.parquet'")
cn.execute("create view mm as select * from '/tmp/db/data/universe/membership_intervals.parquet'")
cn.execute("create view nt as select distinct ticker,date from read_csv_auto('/tmp/db/data/no_trade_days.csv')")
cn.execute("create view bad as select distinct ticker from read_csv_auto('/tmp/db/data/recycled_tickers.csv',all_varchar=true)")
cn.execute("""create table subs as select m.ticker,s.date from mm m join
(select distinct date from px where ticker='SPY' and date between '2005-01-01' and '2025-12-31') s
on m.start<=s.date and (m."end" is null or s.date<m."end")""")
check=cn.execute("""select count(*) as covered, count(distinct (subs.ticker,subs.date)) as distinct_keys,
countif(p.adj_close is null or not isfinite(p.adj_close) or p.adj_close<=0) as unpriced,
countif(nt.date is not null or p.source='carried-patch') as notrades,
countif(bad.ticker is not null) as quarantined,
countif(p.close is null or p.close<=0 or not isfinite(p.close)) as bad_close
from subs left join px p using(ticker,date) left join nt on nt.ticker=subs.ticker and nt.date=subs.date left join bad on bad.ticker=subs.ticker""").df()
report('coverage',check.to_dict('records'))
save_csv(cn.execute("""select subs.ticker,subs.date,p.close,p.adj_close,p.source,nt.date is not null as excluded_session,bad.ticker is not null as blocked_id from subs left join px p using(ticker,date) left join nt on nt.ticker=subs.ticker and nt.date=subs.date left join bad on bad.ticker=subs.ticker
where nt.date is not null or p.source='carried-patch' or bad.ticker is not null or p.adj_close is null or p.adj_close<=0 or not isfinite(p.adj_close) order by subs.ticker,subs.date""").df(),'exceptions.csv')
gu=cn.execute("select date,adj_close from px where ticker='GLD' order by date").df().set_index('date').adj_close.reindex(D)
assert np.array_equal(gu.to_numpy(),g,equal_nan=True)
m=cn.execute("select * from mm").df()
print('MEMBERS',m.shape, 'end',cn.execute("select max(date) from px").fetchone())
end=np.flatnonzero(U.any(axis=1));rs={};cand={};rows=[];events=[];invalid=[]
for h,t in enumerate(end):
    if D[t].year<2004:continue
    j=end[h-12];pool=np.flatnonzero(U[t])
    elig=np.isfinite(P[t-149:t+1]).all(0)&np.isfinite(P[j])
    li=sorted([int(k) for k in pool if elig[k]],key=lambda k:-P[t,k]/P[j,k])
    rs[t]=li
    for k in pool[~elig[pool]]:
        invalid.append([D[t],N[k],'end' if not np.isfinite(P[t,k]) else 'start' if not np.isfinite(P[j,k]) else 'history'])
    ind={}
    for k in li:
        ind.setdefault(sec.get(N[k],N[k]),k)
        if len(ind)==3:break
    b3=list(ind.values())
    cand[t]=set(li[:6]+b3)
    if D[t].year<2005:continue
    rows.append([D[t],len(pool),len(li),','.join(N[k] for k in li[:6]),','.join(N[k] for k in b3)])
    for k in sorted(cand[t]):
        stop=min(len(D),end[h+12]+2 if h+12<len(end) else len(D))
        miss=np.flatnonzero(~np.isfinite(P[t+1:stop,k]))
        if len(miss):
            u=t+1+miss[0]
            events.append([D[t],N[k],D[u-1],D[u],len(miss),bool(np.isfinite(P[u:,k]).any()),k in li[:3]+b3,k in li[:6]])
save_csv(pd.DataFrame(invalid,columns=['date','ticker','reason']),'formation.csv')
save_csv(pd.DataFrame(rows,columns=['date','members','valid','top6','b3']),'basket.csv')
ev=pd.DataFrame(events,columns='anchor ticker last missing n resumed r3a top6'.split())
save_csv(ev,'all_anchors.csv')
print('DECEMBER',ev[ev.anchor.dt.month==12].to_string(index=False))
print('ALL',ev.ticker.value_counts().to_dict())
# Keep a small local replay fixture for exactly the original December rankings.
# Price observations beyond the chosen quota are left missing. No substitution for delisted names.
keep={'SPY'}
for t in cand:
    if D[t].month==12 and D[t].year>=2005:keep.update(N[k] for k in cand[t])
extra_ids=set(ev.ticker)|{'KMI','AGN','AGN-201503','ABBV','ENB','SIVB','SBNY','AMGN','CI','T','TMUS','BMY','CVX','STZ','DOW','FIS','MPC','WBD','BRCM-201601','AVGO','ACT','DIS','VZ','CHTR','S-202004','F','WMB','WBD-202610','AET','CVS','BAX','BKR','PM','MO'}
cn.register('wanted',pd.DataFrame({'ticker':sorted(extra_ids)}))
raw=cn.execute("""select date,ticker,close,adj_close,dividends,stock_splits,source from px join wanted using(ticker) where date>='2005-01-01' order by ticker,date""").df()
small=[]
for n,dt in ev.groupby('ticker')['missing'].min().items():
    a=raw[(raw.date>=dt-pd.Timedelta(days=6))&(raw.date<=dt+pd.Timedelta(days=15))]
    small.append(a[a.ticker.isin([n,'KMI','AGN','ENB','TMUS','CI','T','MPC','AVGO','WMB','BMY','CVS','VZ','CHTR','DIS','ACT'])])
save_csv(pd.concat(small).drop_duplicates(),'prices_near_exit.csv')
save_csv(m[m.ticker.isin(extra_ids)],'identities.csv')
spycols=sorted(keep);tabs=np.full((len(D),len(spycols)),np.nan);tabs[:,spycols.index('SPY')]=S
ranks={}
for t,li in rs.items():
    ranks[D[t].strftime('%Y-%m-%d')]=[[N[k] for k in li[:6]],[n for n in spycols if idx[n] in li]]
    if D[t].year>=2005 and D[t].month==12:
        for k in cand[t]:
            col=spycols.index(N[k]);sl=slice(max(0,t-750),min(len(D),t+280));tabs[sl,col]=P[sl,k]
np.savez_compressed(out/'sample.npz',dates=z['d'],names=np.array(spycols),px=tabs,gold=g)
(out/'ranks.json').write_text(json.dumps(ranks))
(out/'sectors.json').write_text(json.dumps({n:sec.get(n,n) for n in N}))
for f in ['cash.csv','rates.csv']:
    (out/f).write_bytes(Path('frozen',f).read_bytes())
def pack(group,names):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as zp:
        for f in names:zp.write(out/f,arcname=f)
    v=b.getvalue();print('CHECKSUM',group,len(v),hashlib.sha256(v).hexdigest())
    # Serialized regression fixtures, constructed exclusively from this repo's public data.
    for i in range(0,len(v),4800):print('FIXTURE',group,i,base64.b64encode(v[i:i+4800]).decode())

# Independent current-vintage comparison. Do not overwrite the frozen panel.
a=Path('/tmp/latest.parquet')
if a.exists() and digest(a)=='0e01cd5b16af4eb5cd3a86b9981440e0c347a1493eeded0f2951b0b288ef84ba':
    cn.execute("create view fresh as select * from '/tmp/latest.parquet'")
    cmp=cn.execute("""with paired as (
    select s.ticker,s.date,p.adj_close as a,f.adj_close as b,p.close as pa,f.close as pb,
    lag(p.adj_close) over w as x,lag(f.adj_close) over w as y from subs s left join px p using(ticker,date) left join fresh f using(ticker,date) window w as (partition by s.ticker order by s.date))
    select count(*) as pairs,countif(b is null) as absent,countif(pa<>pb) as close_changes,
    countif(abs(a/x-b/y)>0.0001) as over1bp,countif(abs(a/x-b/y)>0.01) as over100bp,max(abs(a/x-b/y)) as max_diff from paired""").df()
    report('vintage',cmp.to_dict('records'))
else:
    print('No pinned update. Use local mirror.');cn.execute('create view fresh as select * from px')
pool26=sorted({N[k] for t in (end[-1],end[-13]) for k in cand[t]}|{'SPY','GLD','WBD','WBD-202610','LITE','CIEN','SNDK','NEM','HOOD','STX','MU','WDC'})
cn.register('u26',pd.DataFrame({'ticker':pool26}))
new=cn.execute("""select date,ticker,close,adj_close,dividends,stock_splits,source from fresh join u26 using(ticker) where date between '2025-12-31' and '2026-12-15' order by ticker,date""").df()
print('BRIDGE',new.groupby('ticker').date.agg(['max','count']).to_string())
save_csv(new,'bridge.csv')
q=cn.execute("""with sessions as (select max(date) d from fresh where ticker='SPY' and date between '2025-01-01' and '2026-11-30' group by year(date),month(date)), ends as (select d,lag(d,12) over(order by d) j from sessions),
u as (select e.d,e.j,m.ticker from ends e join mm m on e.d>=m.start and (m."end" is null or e.d<m."end") where e.j is not null),
x as (select u.d,u.ticker,p.adj_close / p0.adj_close as gross from u
join fresh p on u.ticker=p.ticker and p.date=u.d join fresh p0 on u.ticker=p0.ticker and p0.date=u.j)
select * from x qualify row_number() over (partition by d order by gross desc,ticker)<=6 order by d,gross desc,ticker""").df()
save_csv(q,'recent_rank.csv')


from supplement import run
run(cn,out,save_csv,lambda *args:None)
mr=cn.execute("select date,ticker,close,adj_close,source from px where ticker='MRK' and date between '2009-11-02' and '2009-11-13' order by date").df()
print('MRK',mr.to_string(index=False))
save_csv(mr,'mrk.csv')
import sys
sys.argv=[sys.argv[0]]
from grid import run as run_grid
errors=run_grid(out,N,D,P,g,rs)
pack("resolved",["mrk.csv","settlements.csv","settled_grid.csv","grid_errors.csv"])
assert not errors
