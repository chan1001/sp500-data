"""SLX70/72. Sensitivity and integrity checks, no outcome tests."""
from study import *
from statistics import NormalDist
import subprocess
n=NormalDist()
tests=json.loads(subprocess.check_output(['node','lab65/chain_diagnostic.mjs']))
assert len(tests)==21 and all(x['pass'] for x in tests)
# SLX65's scope is never asserted true for empirical records.
a=block[block.acc.isin(['0001104659-24-110213','0001193125-18-328135'])]
assert len(a)==2
d=pd.read_csv(O/'original_D.csv',dtype={'issuer':str,'actor':str})
q=pd.read_csv(O/'quarters.csv')
assert len(q)==12 and not q.matched_switch.any()
assert set(q.loc[q['switch'],'acc'])==set(a.acc)
assert q.loc[q.issuer.eq(1679273),'day'].nunique()==1
for col in ['first_g','first_d','previous']:
    good=d[col].notna()&~d.tie
    date=d.loc[good,col].map(block.set_index('acc').day)
    assert (date<pd.to_datetime(d.loc[good,'day'])).all()
v=d[d.matched_switch]
assert (v.links==1).all() and v.acc.is_unique
power=[]
for family in (1,4):
    z=n.inv_cdf(1-.05/(2*family))+n.inv_cdf(.8)
    for effect in (.1,.2,.3,.5):
        power.append(dict(illustrative_family=family,standardized_effect=effect,independent_N=math.ceil((z/effect)**2),MDE_at_observed_proxy_n=z/math.sqrt(len(v))))
save(pd.DataFrame(power),'precision')
print('scope: tests, matched, issuer, actor, years, groups',len(tests),len(v),v.issuer.nunique(),v.actor.nunique(),v.year.nunique(),v.group_listed.sum())
# Public-time exclusions: prospective source would have to document original timestamps.
p=pd.read_csv(O/'report_pairs.csv.gz',parse_dates=['day','accept','changed','filed','prevday','period'])
p=p[p.linked].copy()
clean=reg.accept.dt.normalize().eq(reg.filed)&reg.changed.eq(reg.filed)
ok=set(reg.loc[clean,'acc'])
p['both_dates_aligned']=p.acc.isin(ok)&p.prev.isin(ok)
p['off_date']=p.accept.dt.normalize().ne(p.filed)
p['late_edit']=p.changed.gt(p.filed)
p['delta_week']=p.delta.abs().gt(7)
p['aligned_week']=p.both_dates_aligned&p.delta_week
p['cycle']=pd.cut(p.day.dt.year,[2009,2014,2019,2024],labels=['10-14','15-19','20-24'])
s=p.groupby(['form','cycle'],observed=True).agg(rows=('acc','size'),aligned=('both_dates_aligned','sum'),off_date=('off_date','sum'),late_edit=('late_edit','sum'),drift_over_week=('delta_week','sum'),aligned_over_week=('aligned_week','sum')).reset_index()
print(s.to_string(index=False));save(s,'cadence_stress')
save(p[p.off_date|p.late_edit].sort_values('lag',ascending=False),'date_exceptions')
# No use of a current ticker label to select the historical investment pool.
active=db.sql("""select distinct ticker,year0 from link cross join (values (2018),(2024)) years(year0)
where lo<=make_date(year0,12,31) and (hi is null or hi>make_date(year0,10,1))""").df()
known=pd.read_csv('lab62/results/identity.csv')
for y in [2018,2024]:
    assert set(active.loc[active.year0==y,'ticker'])==set(known.loc[known.year==y,'ticker'])
cs=pd.read_csv(O/'campaigns.csv')
assert len(cs)==12
for a in cs.itertuples():
    for t in a.ticker_x.split('+'):
        b=known[(known.ticker==t)&(known.year==a.year)]
        assert len(b)==1 and b.iloc[0].entry<=a.day and (pd.isna(b.iloc[0].exit) or a.day<b.iloc[0].exit)
print('windows, intervals, prior order and admission assertions passed')
# Independent local filing panel as an asymmetric positive control; not a complete denominator.
refs=[]
for path in ['lab31/results/panel.csv.gz','lab32/panel.csv']:
    b=pd.read_csv(path,dtype={'cik':str})[['ticker','cik','accn','filed','end']].dropna().drop_duplicates(['cik','accn'])
    b=b.rename(columns={'cik':'issuer','accn':'acc','filed':'reference_date'})
    b['origin']=path
    b=b.merge(reg[['issuer','acc','period','filed','day','form']],how='left',on=['issuer','acc'],validate='one_to_one')
    b['found']=b.form.notna();b['same_file']=b.filed.eq(pd.to_datetime(b.reference_date))
    b['same_end']=b.period.eq(pd.to_datetime(b.end));b['bound_later']=b.day.gt(pd.to_datetime(b.reference_date))
    print(path,len(b),b[['found','same_file','same_end','bound_later']].sum().to_dict())
    refs.append(b)
save(pd.concat(refs,ignore_index=True),'filing_control')
# Distinguish historical proxy coverage gaps from actual sparsity.
surveys=[]
for y in range(2010,2025):
    for mo in [3,6,9,12]:
        t=cal[(cal.year==y)&(cal.month==mo)][-1]
        surveys.append(db.execute("""with b as (select l.ticker, count(distinct (o.sec_id,o.cik)) filter(where o.cik is not null) n,min(o.cik) i
          from link l left join obs o on l.root=o.ticker and o.as_of<? and o.as_of>=? - interval 365 day
          where l.lo<=? and (l.hi>? or l.hi is null) group by l.ticker),
          v as(select *,count(*) over(partition by i) same_issuer from b)
          select ? as snapshot,count(*) members,countif(n=0) missing,countif(n>1) conflicts,
          countif(n=1 and same_issuer=1) unique_ids from v""",[t,t,t,t,t]).df())
su=pd.concat(surveys,ignore_index=True)
save(su,'quarter_identity')
print(su.iloc[[3,7,35,-1]].to_string(index=False))
