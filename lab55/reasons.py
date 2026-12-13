from pathlib import Path
import json,gzip,re,hashlib,pandas as pd
from bs4 import BeautifulSoup as BS
P=Path('lab55');rows=[]
for r in json.load(open(P/'reasons/manifest.json')):
    if not r.get('path'):continue
    f=Path(r['path']);b=f.read_bytes()
    if f.suffix=='.gz':b=gzip.decompress(b)
    assert hashlib.sha256(b).hexdigest()==r['sha256']
    s=BS(b,'lxml')
    for label in s.find_all(string=re.compile(r'inventory financing|investment in plant|merger\s+or\s+acquisition\s+financing',re.I)):
        q=' '.join(label.lower().split())
        direction=re.search(r"(increased|decreased)[.:]?$",q)
        if not direction or len(q)>125:continue
        concept='inventory' if 'inventory' in q else 'capex' if 'plant' in q else 'ma'
        t=label.find_next('table')
        if not t:continue
        vals={}
        for tr in t.find_all('tr'):
            a=[' '.join(x.text.lower().split()).strip('.') for x in tr.find_all(['td','th'])]
            if len(a)>1 and a[1].isdigit():vals[a[0]]=int(a[1])
        status='unmatched'
        keys=['not important','somewhat important','very important','total']
        z=dict(survey=r['key'],question=q,concept=concept,direction=direction[1])
        if all(k in vals for k in keys):
            n,u,v,total=[vals[k] for k in keys]
            if n+u+v==total and total>0:
                status='counts';z.update(n=total,some=u,very=v,not_important=n,share=(u+v)/total)
        rows.append(dict(**z,status=status))
x=pd.DataFrame(rows).drop_duplicates()
# The second 2020Q2 set is a separate special module (27A-H), after regular question 4.
dup=x.duplicated(['survey','concept','direction']);assert set(x[dup].survey)=={'2020Q2'}
x=x[~dup].copy()
assert not x.duplicated(['survey','concept','direction']).any()
x.to_csv(P/'results/reasons.csv',index=False)
print(x.groupby(['concept','direction','status']).size(),x.survey.nunique())
# Distinct conditional denominators. This describes financing, not realized investment.
info=pd.read_csv(P/'results/quarters.csv',index_col=0)
dates=pd.read_csv(P/'results/checks.csv',index_col=0)
v=x[x.status=='counts'].pivot(index='survey',columns=['concept','direction'],values=['share','n'])
v.columns=['_'.join(k) for k in v.columns]
v=v.join(info[['bound','tight','demand','pdf_release']]).join(dates.date.rename('reason_update'))
v['reason_bound']=v[['bound','reason_update']].fillna('').max(axis=1)
v['min_n']=v.filter(regex='^n_').min(axis=1)
for k in ('capex','inventory','ma'):
    v[k+'_balance']=v['share_'+k+'_increased']-v['share_'+k+'_decreased']
v.to_csv(P/'results/financing.csv')
print(v.filter(regex='balance|^tight|^demand').corr(),len(v),sum(v.min_n<10))
