"""Retrospective original/amendment ambiguity. Never replace the first disclosure."""
from audit import *
s=read('submission').drop_duplicates('acc').copy()
o=read('reportingowner')[['acc','rptOwnerCik']].drop_duplicates()
s['owners']=s.acc.map(o.sort_values('rptOwnerCik').groupby('acc').rptOwnerCik.agg('|'.join))
s['at']=clock(s.acceptanceDatetime);s['change']=date(s.dateOfFilingDateChange)
s['bound']=s[['at','change','fd']].max(axis=1)
s['year']=s.fd.dt.year
s['orig_date']=date(s.dateOfOriginalSubmission)
assert s.owners.notna().all()
res=[]
for y in [2018,2024]:
    q=s[s.year==y];a=q[q.documentType=='4/A'];b=q[q.documentType=='4']
    link=a.merge(b,left_on=['issuerCik','owners','orig_date'],right_on=['issuerCik','owners','fd'],suffixes=('_a','_b'))
    valid=link[(link.bound_a>=link.bound_b)&(link.at_a>=link.at_b)]
    n=valid.groupby('acc_a').acc_b.nunique().reindex(a.acc,fill_value=0)
    c=pd.read_csv(O/f'candidates_{y}.csv');hit=c.acc.isin(valid.acc_b)
    assert (date(c.when)<pd.Timestamp(f'{y}-12-31')).all()
    r=dict(year=y,amendments=len(a),prior_quarter_or_earlier=int((a.orig_date<pd.Timestamp(f'{y}-10-01')).sum()),
           no_link=int((n==0).sum()),one_link=int((n==1).sum()),many_links=int((n>1).sum()),
           pilot_candidate_filings_with_possible_amendment=int(c[hit].acc.nunique()),orig4_on_or_after_dec31=int((b.bound>=pd.Timestamp(f'{y}-12-31')).sum()),cross_year=int((b.bound.dt.year>y).sum()))
    assert sum(r[k] for k in ('no_link','one_link','many_links'))==len(a)
    res.append(r)
print(res)
pd.DataFrame(res).to_csv('lab62/amend.csv',index=False)
