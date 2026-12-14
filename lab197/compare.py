"""PQM F/G comparison. Run python3 lab197/compare.py from root. No additional packages."""
import gzip,csv,math,statistics as st,json,hashlib
from pathlib import Path
def load(p,sha):
    raw=Path(p).read_bytes()
    assert hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest()==sha
    return list(csv.DictReader(gzip.open(p,'rt')))
C=load('lab83/results/benchmark_nav.csv.gz','0ef0c78dbd93e514c9baf39a0617cbbd1b1a99c8')
M=load('lab20/results/nav.csv.gz','7c96cd154de315fbae61662f4e78c0cfb5e3aea3')
dates=[x['date'] for x in C]
assert dates==[x['date'] for x in M]==sorted(set(dates))
k=dates.index('2010-12-31')
d=dates[k:]
def lr(x,i):return math.log(x[i]/x[i-1])
def compare(sc='primary',mult=1.5):
    F,A=[[float(r['RSI70_candidate_missing_defer__'+name+'__'+sc]) for r in C[k:]] for name in ['cash','dynamic_vote']]
    L,V,H=[[float(r['actual__R35_'+name+'__'+sc]) for r in M[k:]] for name in ['cash','dynamic_vote','dynamic_always']]
    G=[1.]; overlaps=[]
    for i in range(1,len(d)):
        if abs(lr(H,i)-lr(V,i))>1e-10 and max(abs(lr(F,i)-lr(L,i)),abs(lr(A,i)-lr(V,i)))>1e-10:overlaps.append(d[i])
        G.append(G[-1]*math.exp(lr(A,i)+(lr(H,i)-lr(V,i))*(mult if '2015-11-02'<d[i]<='2015-12-01' else 1)))
    assert overlaps[0]=='2015-11-02' and overlaps[-1]=='2015-12-01' and len(overlaps)==21
    return [x/F[0] for x in F],G
def peaks(p,begin,end):
    h=begin;dd=0;a=b=h
    for i in range(begin,end+1):
        if p[i]>=p[h]:h=i
        if p[i]/p[h]-1<dd:dd=p[i]/p[h]-1;a,b=h,i
    return 100*dd,a,b
def stat(p):
    n=len(p)-1;g=(p[-1]/p[0])**(252/n)-1
    r=[p[i]/p[i-1]-1 for i in range(1,n+1)]
    dd,a,b=peaks(p,0,n)
    rec=next((d[i] for i in range(b+1,n+1) if p[i]>=p[a]),None)
    worst={j:min((100*(p[i]/p[i-j]-1),d[i-j],d[i]) for i in range(j,n+1)) for j in [1,21,63,252]}
    over=0;h=p[0]
    for x in p:
        h=max(h,x);over+=x/h<.9
    return dict(cagr=100*g,total_multiple=p[-1]/p[0],vol=100*st.stdev(r)*math.sqrt(252),mdd=dd,peak=d[a],trough=d[b],recovery=rec,worst=worst,days_below_minus10=over)
def ann(p,i,j):return 100*(p[j]/p[i]-1)
end=[i for i in range(len(d)) if i==len(d)-1 or d[i][:7]!=d[i+1][:7]]
yr=[i for i in end if d[i][5:7]=='12']
def annual(f,g):
    return [[int(d[j][:4]),ann(f,i,j),ann(g,i,j),ann(g,i,j)-ann(f,i,j),peaks(f,i,j)[0],peaks(g,i,j)[0]] for i,j in zip(yr,yr[1:])]
def roll(f,g,n):
    vals=[(100*((g[j]/g[i])**(12/n)-(f[j]/f[i])**(12/n)),d[i],d[j]) for i,j in zip(end,end[n:])]
    return [sum(v[0]>1e-8 for v in vals),len(vals),min(vals),max(vals)]
def compare_dd(f,g):
    a=0;ep=[]
    for i in range(1,len(d)+1):
        if i==len(d) or f[i]>=f[a]:
            b=min(i,len(d)-1);loss=peaks(f,a,b)[0]
            if loss<=-15:ep.append([d[a],d[b],loss,peaks(g,a,b)[0]])
            a=i
    return ep
f,g=compare()
tests={}
for sc,m in [('primary',1),('primary',2),('cost30',1.5),('unresolved_zero',1.5)]:
    x,y=compare(sc,m)
    tests[str((sc,m))]=[stat(x)['cagr'],stat(y)['cagr'],sum(t[3]>1e-8 for t in annual(x,y)),stat(x)['mdd'],stat(y)['mdd']]
ar=annual(f,g)
ex=sorted([(100*math.log((100+t[2])/(100+t[1])),t[0]) for t in ar],reverse=True)
q=[v/u for u,v in zip(f,g)]
summary=dict(F=stat(f),G=stat(g),relative=stat(q),rolling={n:roll(f,g,n) for n in [12,36,60]},annual=ar,checks=tests,episodes=compare_dd(f,g),median=st.median(t[3] for t in ar),top3=ex[:3],top3_share=sum(a for a,b in ex[:3])/sum(a for a,b in ex),under_start=sum(x<1 for x in q),last_below_start=max(t for t,x in zip(d,q) if x<1))
import itertools,base64
t=json.loads(gzip.decompress(base64.b64decode(json.loads(Path("evidence/sl03b2_frozen_target_bridge.json").read_text())["base64"])))
by={e:w for s,e,w in t["rows"]}
flat=[]
for flag,idx in itertools.groupby(range(1,len(d)),key=lambda i:not by[d[i]]):
    if flag:
        ix=list(idx);a=ix[0];b=ix[-1]
        flat.append([d[a],d[b],len(ix),ann(f,a,b),ann(g,a,b),peaks(g,a,b)[0]])
summary['zero_stock_windows']=flat
summary['pre2024']=[stat(x[:yr[-3]+1])['cagr'] for x in [f,g]]
summary['wins_inside_flat']=sum(t[4]>t[3] for t in flat)
assert len(yr)==16 and len(d)==3773
print(json.dumps(summary,indent=2))
