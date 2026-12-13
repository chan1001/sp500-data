"""Run from repo root with python3 lab190/audit.py. Python standard library only."""
import csv,gzip,json,math,sys,statistics as st
from pathlib import Path
def read(p):
    with gzip.open(p,'rt') as f:return list(csv.DictReader(f))
c,m=map(read,sys.argv[1:] or ['lab83/results/benchmark_nav.csv.gz','lab19/results/nav.csv.gz'])
dates=[x['date'] for x in c]
assert dates==sorted(set(dates))==[x['date'] for x in m] and len(dates)==4025
N=len(c)
def start(y):return next(i for i,t in enumerate(dates) if int(t[:4])>=y)-1
def stats(p,y=2011,last=2025):
    i=start(y);j=start(last+1) if last<2025 else N-1
    h=p[i];dd=0;peak=trough=top=i
    for k in range(i+1,j+1):
        if p[k]>=h:h=p[k];top=k
        if p[k]/h-1<dd:dd=p[k]/h-1;peak=top;trough=k
    return [100*((p[j]/p[i])**(252/(j-i))-1),100*dd,dates[peak],dates[trough]]
def blend(A,b,y,fee):
    u,v=1.,0.;p=[1.]*N
    for i in range(start(y)+1,N):
        u*=A[i]/A[i-1];v*=b[i]/b[i-1]
        if dates[i][:4]!=dates[i-1][:4]:
            t=u+v-2*fee*abs(v-.2*(u+v));u=.8*t;v=.2*t
        p[i]=u+v
    return p
def path(mode,s):
    return [float(z['RSI70_candidate_missing_defer__'+mode+'__'+s]) for z in c]
def annual(p,y):
    i=start(y);j=start(y+1) if y<2025 else N-1
    return 100*(p[j]/p[i]-1)
out={}
for sc in ['primary','cost30','unresolved_zero']:
    F,A=[path(mode,sc) for mode in ['cash','dynamic_vote']]
    edge=[100*math.log((100+annual(A,y))/(100+annual(F,y))) for y in range(2011,2026)]
    rob={'edge':edge,'median':st.median(edge),'top3_share':sum(sorted(edge)[-3:])/sum(edge),
         'excluding_top3':sum(sorted(edge)[:-3]),'windows':{}}
    for l,h in [(2010,2025),(2011,2025),(2011,2015),(2016,2020),(2021,2025),(2011,2023)]:
        rob['windows'][str(l)+'-'+str(h)]=[stats(x,l,h) for x in (F,A)]
    factor,control=[[float(z[k+'__'+sc]) for z in m] for k in ('margin_prior365','margin_mom_prior365')]
    assert all(abs(a-b)<1e-6 for a,b in zip(factor[:start(2021)+1],control[:start(2021)+1]))
    spy=[float(x['SPY__'+sc]) for x in c]
    for y in (2021,2022):
        paths=[A]+[blend(A,b,y,.003 if sc=='cost30' else .001) for b in [factor,control,spy]]
        rob[str(y)]={'metrics':[stats(x,y) for x in paths],'annual':[[annual(x,k) for x in paths] for k in range(y,2026)]}
    out[sc]=rob
ep={}
for mode in ('cash','dynamic_vote'):
    p=path(mode,'primary');z=path(mode,'unresolved_zero')
    i=next(i for i in range(N) if abs(p[i]-z[i])>1e-7)
    assert dates[i]=='2012-05-25'
    ep[mode]={'divergence':dates[i],'loss_fraction':1-z[i]/p[i],'sensitivity':{}}
    for value in [0,14.65,28.10,28.75,29.32]:
        # Sensitivity of published paths, not security-level reconstruction.
        q=[b+(a-b)*value/28.75 for a,b in zip(p,z)]
        ep[mode]['sensitivity'][value]=stats(q)
out['ep']=ep
p,z=[[float(t['margin_prior365__'+s]) for t in m] for s in ('primary','unresolved_zero')]
out['margin_first_divergence']=next(dates[i] for i in range(N) if abs(p[i]-z[i])>1e-7)
if len(sys.argv)==1:
    coverage=json.loads(Path('lab19/results/result.json').read_text())['coverage']
    assert [x['year'] for x in coverage if x['margin_prior365']['active'] and x['year']<2025]==list(range(2020,2025))
    assert 'CXO' in next(x for x in coverage if x['year']==2020)['picks']['margin_prior365']
    prior=json.loads(Path('lab187/results.json').read_text())
    for trial in prior:
        for a,k in zip(out[trial['sc']]['2022']['metrics'],[1,3,2,4]):
            assert max(abs(a[j]-trial['full'][k][j]) for j in [0,1])<1e-8
print(json.dumps(out,indent=2))