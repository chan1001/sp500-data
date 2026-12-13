"""Qualification only. No security outcomes. All history seen."""
import itertools
import pandas as pd,numpy as np,duckdb,sys,json,hashlib,re,math
from pathlib import Path
from pqm_signal_lab_sl04a import EXPECTED,digest
P=Path('lab72');S=P/'source';O=P/'results';O.mkdir(exist_ok=True)
m=json.load(open(S/'manifest.json'));D=Path(sys.argv[1])/'input/data'
meta={}
def save(x,k):
    x.to_csv(O/(k+'.csv.gz'),index=False,compression=dict(method='gzip',mtime=0)) if len(x)>1600 else x.to_csv(O/(k+'.csv'),index=False)
def table(k):
    p=S/(k+'.csv.gz');z=m[k+'.zip'];assert z['status']=='verified' and digest(p)==z['projection_sha']
    a=pd.read_csv(p,dtype=str,keep_default_na=False);assert len(a)==z['projected']
    b=a.drop_duplicates().copy()
    b['accept']=pd.to_datetime(b.accepted,format='%Y%m%d%H%M%S',errors='coerce')
    for c in ['filed','changed','period']:b[c]=pd.to_datetime(b[c],format='%Y%m%d',errors='coerce')
    b['day']=b[['filed','changed','accept']].max(axis=1).dt.normalize()
    b['ok']=b.accept.notna()&b.filed.notna()&b.acc.str.fullmatch(r'\d{10}-\d{2}-\d{6}')
    b['year']=b.day.dt.year
    meta[k]=dict(rows=len(a),unique_rows=len(b),accessions=b.acc.nunique(),no_time=int(b.accept.isna().sum()),last_file=str(b.filed.max().date()),bounded_after_filed=int((b.day>b.filed).sum()))
    return b
block=table('lbh_blockholders');proxy=table('lbh_proxies')
assert block.acc.is_unique and proxy.acc.is_unique
reg=pd.concat([table('lcf_annual'),table('lcf_quarterly')],ignore_index=True)
db=duckdb.connect()
db.execute('set threads=2')
for key,file,tab in [('prices','prices.parquet','px'),('membership','universe/membership_intervals.parquet','mem'),('no_trade','no_trade_days.csv','nt'),('recycled','recycled_tickers.csv','rec')]:
    assert digest(D/file)==EXPECTED[key]
    (db.read_parquet if file.endswith('parquet') else db.read_csv)(str(D/file)).create_view(tab)
obs=pd.read_csv(S/'obs.csv.gz',dtype={'cik':str},parse_dates=['as_of'])
db.register('obs',obs)
db.execute("""create table link as select m.ticker, replace(replace(regexp_replace(m.ticker,'-[0-9]{6}(_crsp)?$',''),'.','-'),'/','-') root,m.start as lo,m."end" as hi from mem m""")
cal=pd.DatetimeIndex(db.sql("select date from px where ticker='SPY' order by date").df().date)
# Only security existence, no outcomes. Strict past, active at bound and next close.
def match(df):
    keys=df[['issuer','day']].drop_duplicates().dropna().copy()
    i=cal.searchsorted(keys.day,side='right');keys['session']=cal.to_numpy()[i.clip(max=len(cal)-1)]
    keys.loc[i==len(cal),'session']=pd.NaT
    db.register('keys0',keys)
    r=db.sql("""with l as (
      select distinct k.issuer,k.day,k.session,t.ticker,o.sec_id,t.hi
      from keys0 k join obs o on k.issuer=o.cik and o.as_of<k.day and o.as_of>=k.day-interval 365 day
      join link t on t.root=o.ticker and t.lo<=k.day and (t.hi is null or t.hi>k.day)
      where not exists(select 1 from obs j where j.ticker=o.ticker and j.as_of<k.day and j.as_of>=k.day-interval 365 day
      and (j.cik!=o.cik or j.sec_id!=o.sec_id))
    ),g as (select issuer,day,count(*) links,min(ticker) ticker,min(sec_id) sec_id,
      bool_and(hi is null or hi>session) still_member from l group by issuer,day)
    select k.*,coalesce(g.links,0) links,case when g.links=1 then g.ticker end ticker,
      case when g.links=1 then g.sec_id end sec_id,
      coalesce(g.links=1 and g.still_member and p.source!='carried-patch' and p.close>0 and isfinite(p.close)
        and n.ticker is null and a.ticker is null,false) proxy_ok
    from keys0 k left join g using(issuer,day)
      left join px p on p.date=k.session and p.ticker=g.ticker
      left join nt n on n.date=k.session and n.ticker=g.ticker left join rec a on a.ticker=g.ticker""").df()
    return df.merge(r,how='left',on=['issuer','day'],validate='many_to_one')
def chain(x):
    a=x[x.form.isin(['SC 13D','SC 13G','SC 13D/A','SC 13G/A'])].copy()
    # No retroactive invalidation by later records. Same-day ordering deliberately unresolved.
    a=a.sort_values(['day','acc']);states={};rows=[]
    for (day,i,c),batch in itertools.groupby(a.sort_values(['day','issuer','actor','acc']).itertuples(),lambda r:(r.day,r.issuer,r.actor)):
        g=list(batch)
        if pd.isna(day):continue
        v=states.setdefault((i,c),dict(G='',D='',last='',gap=False,group='',lastform=''))
        tie=len(g)>1
        for r in g:
            family=r.form[5];amend=r.form.endswith('/A')
            issues=not c or not r.ok or tie
            status='BASE_G'
            if issues:status='MISSING_OR_TIE'
            elif amend:status='PRIOR_BASE_ONLY' if v[family] else 'ORPHAN_AMEND'
            elif family=='D':
                if v['D']:status='REPEAT_D'
                elif v['gap']:status='UNCERTAIN_HISTORY'
                elif not v['G']:status='NO_OBSERVED_G'
                else:status='G_THEN_D'
            rows.append((r.acc,v['last'],v['G'],v['D'],v['gap'],tie,status,bool(r.group_hash),bool(r.group_hash and v['group'] and r.group_hash!=v['group'])))
        for r in g:
            family=r.form[5];amend=r.form.endswith('/A')
            if tie or not r.ok or not c or (amend and not v[family]):v['gap']=True
            if not amend and not v[family]:v[family]=r.acc
            v.update(last=r.acc,lastform=r.form,group=r.group_hash)
    return pd.DataFrame(rows,columns=['acc','previous','first_g','first_d','uncertain','tie','label','group_listed','group_change'])
def run():
    a=chain(block)
    for t in ['2018-12-31','2024-09-30','2024-12-31']:
        b=chain(block[block.day<=t])
        pd.testing.assert_frame_equal(b,a[a.acc.isin(b.acc)].reset_index(drop=True))
    ev=block.merge(a,on='acc',validate='one_to_one').sort_values(['day','acc'])
    save(ev[['acc','issuer','actor','day','form','previous','first_g','first_d','uncertain','tie','label','group_listed','group_change']],'chains')
    d=match(ev[ev.form.eq('SC 13D')&ev.year.between(2010,2024)])
    d=d.sort_values(['day','acc']);d['switch']=d.label.eq('G_THEN_D')
    d['matched_switch']=d.switch&d.proxy_ok
    save(d,'original_D')
    save(d[d.year.isin([2018,2024])&d.day.dt.month.ge(10)],'quarters')
    save(d.groupby('year').agg(D=('acc','size'),proxy=('proxy_ok','sum'),switch=('switch','sum'),matched_switch=('matched_switch','sum'),groups=('group_listed','sum')).reset_index(),'D_years')
    print('D',len(d),d.proxy_ok.sum(),d.switch.sum(),d.matched_switch.sum(),d[d.matched_switch].issuer.nunique())
    save(ev.groupby(['year','form','label']).size().reset_index(name='n'),'chain_states')
    roster=pd.read_csv(P/'roster.csv',dtype={'issuer':str},parse_dates=['day'])
    z=match(roster)
    counts=[]
    for r in z.itertuples():
        u=ev[(ev.issuer==r.issuer)&(ev.form=='SC 13D')&ev.ok]
        p=proxy[(proxy.issuer==r.issuer)&proxy.ok]
        counts.append([len(u[u.day==r.day]),len(p[p.day==r.day]),len(u[(u.day<r.day)&u.day.ge(r.day-pd.Timedelta(365,'D'))]),len(p[(p.day<r.day)&p.day.ge(r.day-pd.Timedelta(365,'D'))])])
    z[['D_same','proxy_same','D_prior365','proxy_prior365']]=counts
    save(z,'campaigns')
    sub=pd.concat([ev,proxy],ignore_index=True)
    sel=sub[sub.issuer.isin(set(z.issuer)|{'0000092380','0000020520','0001571996'})&sub.year.isin([2018,2024])&~sub.form.str.contains('13G')].sort_values(['day','acc'])
    save(sel[['issuer','actor','form','acc','filed','accepted','changed','day','group_hash']],'crosswalk')
    print(z[['ticker_x','links','proxy_ok','D_same','proxy_same']].to_string(index=False))
    (O/'coverage.json').write_text(json.dumps(meta,indent=1)+'\n')
if __name__=='__main__':run()
