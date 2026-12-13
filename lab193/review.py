"""From repo root run python3 lab193/review.py. No third-party packages."""
import base64, csv, gzip, hashlib, json, math
from pathlib import Path
from statistics import mean
def read(p):
    with gzip.open(p,'rt') as f: return list(csv.DictReader(f))
def digest(p):
    x=Path(p).read_bytes()
    return hashlib.sha1(b'blob %d\0'%len(x)+x).hexdigest()
paths=['lab83/results/benchmark_nav.csv.gz','lab20/results/nav.csv.gz','lab19/results/nav.csv.gz']
c,g,m=map(read,paths)
assert digest(paths[1])=='7c96cd154de315fbae61662f4e78c0cfb5e3aea3'
records=json.loads(Path('lab20/results/result.json').read_text())['records']
raw=json.loads(Path('evidence/sl03b2_frozen_target_bridge.json').read_text())
targets=json.loads(gzip.decompress(base64.b64decode(raw['base64'])))['rows']
flat={execution:len(w)==0 for signal,execution,w in targets}
d=[r['date'] for r in c]
assert len(d)==4025 and sorted(set(d))==d==[r['date'] for r in g]==[r['date'] for r in m]
assert all(t in flat for t in d[1:])
def start(y): return next(i-1 for i,t in enumerate(d) if int(t[:4])>=y)
def stop(y): return start(y+1) if y<2025 else len(d)-1
def stat(p,i,j):
    h=p[i];dd=0
    for k in range(i+1,j+1):
        h=max(h,p[k]);dd=min(dd,p[k]/h-1)
    return [100*((p[j]/p[i])**(252/(j-i))-1),100*dd]
def lr(x,i):return 100*math.log(x[i]/x[i-1])
def spread(a,b,ix):return sum(lr(a,i)-lr(b,i) for i in ix)
def intervals(f,a):
    peak=start(2011);z=[]
    for i in range(peak+1,len(d)+1):
        if i==len(d) or f[i]>=f[peak]:
            end=min(i,len(d)-1)
            low=min(range(peak,end+1),key=f.__getitem__)
            if f[low]/f[peak]<=.85:
                z.append([d[peak],d[low],d[end],i<len(d),stat(f,peak,end)[1],stat(a,peak,end)[1]])
            peak=i
    return z
def sleeve(a,b,y,fee):
    u,w=1.,0.;p=[1.]*len(d)
    for i in range(start(y)+1,len(d)):
        u*=a[i]/a[i-1];w*=b[i]/b[i-1]
        if d[i][:4]!=d[i-1][:4]:
            t=u+w-2*fee*abs(w-.2*(u+w));u,w=.8*t,.2*t
        p[i]=u+w
    return p
out={'git_blobs':{p:digest(p) for p in paths}}
for sc in ('primary','cost30','unresolved_zero'):
    fee=.003 if sc=='cost30' else .001
    def nav(rows,k):return [float(x[k+'__'+sc]) for x in rows]
    F,A=[nav(c,'RSI70_candidate_missing_defer__'+k) for k in ('cash','dynamic_vote')]
    L,V,H=[nav(g,'actual__R35_'+k) for k in ('cash','dynamic_vote','dynamic_always')]
    for p,k in [(L,'cash'),(V,'dynamic_vote')]:
        assert max(abs(u/v-1) for u,v in zip(p,nav(c,'LOCK__'+k)))<1e-10
    gold={x['model']:x['mean_gold'] for x in records if x['path']=='actual' and x['scenario']==sc and x['model'] in ('R35_dynamic_always','R35_dynamic_vote')}
    # Post hoc daily reset mix of H and L. Mean exposure is matched over full 2010–25 only.
    w=gold['R35_dynamic_vote']/gold['R35_dynamic_always']
    mix=[1.]
    for i in range(1,len(d)):
        h=w*H[i]/H[i-1];l=(1-w)*L[i]/L[i-1]
        mix.append(mix[-1]*(h+l-2*fee*abs(h-w*(h+l))))
    z={'mean_gold':gold,'match_fraction_of_H':w,'windows':{},'episodes':intervals(F,A)}
    for y,e in [(2010,2025),(2011,2025),(2011,2023),(2011,2015),(2016,2020),(2021,2025)]:
        z['windows'][str(y)+'-'+str(e)]={k:stat(p,start(y),stop(e)) for k,p in zip(['F','A','LOCK','vote','half','matched'],[F,A,L,V,H,mix])}
    ix=[i for i in range(start(2011)+1,len(d)) if flat[d[i-1]] and flat[d[i]]]
    assert all(abs(lr(F,i)-lr(L,i))+abs(lr(A,i)-lr(V,i))<1e-7 for i in ix)
    z['flat_interior']={}
    for y in ['all']+[str(t) for t in range(2011,2026)]:
        ii=[i for i in ix if y=='all' or d[i].startswith(y)]
        if ii:z['flat_interior'][y]=[len(ii),spread(A,F,ii),spread(H,L,ii),spread(V,H,ii)]
    z['rsi_changed_days']=sum(abs(lr(F,i)-lr(L,i))>1e-8 for i in range(start(2011)+1,len(d)))
    z['B']={}
    for y in [2021,2022]:
        b,q=[sleeve(A,nav(m,k),y,fee) for k in ('margin_prior365','margin_mom_prior365')]
        z['B'][str(y)]={'through2024':[stat(p,start(y),stop(2024)) for p in [b,q]],'full':[stat(p,start(y),stop(2025)) for p in [b,q]],'annual_log_advantage':[spread(b,q,range(start(t)+1,stop(t)+1)) for t in range(y,2026)]}
    out[sc]=z
print(json.dumps(out,indent=2,allow_nan=False))