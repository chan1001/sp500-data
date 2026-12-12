"""SLX18 frozen input adapter. Run from repo root with an empty work directory."""
import json,hashlib,gzip,zipfile,sys,math
from pathlib import Path
from datetime import date,timedelta
from collections import Counter,defaultdict
V=Path('lab18/v1')
F='cash_ttm_margin_change'
P='profit_ttm_change'
D=date.fromisoformat
def require(ok):
    if not ok: raise ValueError('invalid PIT evidence')
def flow(xs,cut):
    require(len(xs) in (2,5) and len({x['tag'] for x in xs})==1)
    for x in xs:
        require(x['accn'] and D(x['start'])<=D(x['end'])<=D(x['filed'])<cut and math.isfinite(float(x['v'])))
    a,b=xs[0],xs[1 if len(xs)==2 else 3]
    for x in (a,b):require(349<=(D(x['end'])-D(x['start'])).days<=379)
    require(D(b['end'])+timedelta(days=1)==D(a['start']))
    v=[float(x['v']) for x in xs]
    if len(xs)==2:
        require((cut-D(a['end'])).days<=180)
        return v[0],v[1],a['end']
    c,p,o=xs[1],xs[2],xs[4]
    require(D(c['start'])==D(a['end'])+timedelta(days=1) and p['start']==a['start'] and o['start']==b['start'])
    durations=[(D(x['end'])-D(x['start'])).days+1 for x in (c,p,o)]
    require(any(all(abs(t-q)<=15 for t in durations) for q in (91,182,273)))
    require(max(durations)-min(durations)<=7 and (cut-D(c['end'])).days<=180)
    return v[0]+v[1]-v[2],v[3]+v[2]-v[4],c['end']
def quarter(ytd,previous,cut):
    # Only additive flows with same scope and filing basis. Never substitute a YTD for Q2/Q3.
    for x in (ytd,previous):require(x['accn'] and D(x['end'])<=D(x['filed'])<cut)
    require(all(ytd[k]==previous[k] for k in ('start','tag','unit','basis','cik')) and ytd['basis'])
    require(76<=(D(ytd['end'])-D(previous['end'])).days<=106)
    return float(ytd['v'])-float(previous['v'])
def check(k,x,cut):
    if k==P:
        a,b,e=flow(x[:-1],cut);s=x[-1]
        require(s['tag']=='Assets' and s['end']==x[0]['end'] and s['accn'] and D(s['end'])<=D(s['filed'])<cut and float(s['v'])>0)
        return (a-b)/float(s['v']),e
    n=len(x)//2
    a,b,e=flow(x[:n],cut);c,d,g=flow(x[n:],cut)
    require(e==g and min(c,d)>0 and [(r['start'],r['end']) for r in x[:n]]==[(r['start'],r['end']) for r in x[n:]])
    return a/c-b/d,e
def read(p):return json.loads(Path(p).read_bytes())
def prepare(w):
    w.mkdir(parents=True,exist_ok=True)
    for name,m in read(V/'manifest.json').items():
        z=V/(name+'.zip')
        assert 'sha256:'+hashlib.sha256(z.read_bytes()).hexdigest()==m['digest']
        zipfile.ZipFile(z).extractall(w/name)
    raw=(w/'slx16b/identity_candidates.json').read_bytes()
    key=lambda r:(r['date'],r['ticker'])
    ids={key(r):r for r in json.loads(raw)}
    assert len(ids)==8503
    sic=json.loads(gzip.decompress((V/'sic.json.gz').read_bytes()))
    by=defaultdict(list)
    for y,m in sic.items():
        for c,s,f,a,form in m.get('rows',[]):
            dt=str(f).replace('-','')[:8]
            if dt.isdigit() and dt.startswith(y) and a:by[str(int(c)).zfill(10),y].append((dt,str(int(s)).zfill(4),a))
    for x in read('evidence/slx17c_sic_primary_spotchecks_20261212.json')['rows']:
        assert any(a==x['adsh'] and s==x['sic'] for (c,y),lst in by.items() if c==x['cik'] for dt,s,a in lst)
    counts=Counter();ledger=[];out=w/'clean'
    for i in range(8):
        p=w/f'slx17a-{i}';q=read(p/'panel.json')
        assert hashlib.sha256(raw).hexdigest()==q['identity_sha256']
        audit={key(r):r for r in read(p/'audit.json')}
        for r in q['rows']:
            ident=ids[key(r)];assert r['cik']==ident['cik']
            cut=D(r['date']);dt=cut.strftime('%Y%m%d')
            z=sorted(t for t in by[r['cik'],dt[:4]] if t[0]<dt)
            if z and len({s for d,s,a in z if d==z[-1][0]})==1:
                r['sic_record']=z[-1];counts['sic']+=1
            ends={};reasons=[]
            for k in (F,P):
                old=r['change'][k]
                if old is None:reasons.append(k+':missing');continue
                try:
                    ev=audit[key(r)];require(ev['cik']==r['cik'])
                    val,end=check(k,ev['evidence'][k],cut)
                    require(math.isclose(val,old,abs_tol=1e-12,rel_tol=1e-12))
                    ends[k]=end;counts[k]+=1
                except (KeyError,TypeError,ValueError,ZeroDivisionError):
                    r['change'][k]=None;counts['reject_'+k]+=1;reasons.append(k+':invalid')
            if len(set(ends.values()))>1:
                r['change'][F]=None;reasons.append('different_end')
            ledger.append([*key(r),r['cik'],r['level'],r.get('sic_record'),reasons])
        dst=out/p.name;dst.mkdir(parents=True,exist_ok=True)
        (dst/'panel.json').write_text(json.dumps(q,allow_nan=False))
    assert len(ledger)==8503
    (w/'ledger.json.gz').write_bytes(gzip.compress(json.dumps(ledger).encode(),mtime=0))
    print('VALIDATED',counts)
    return dict(counts)
if __name__=='__main__':prepare(Path(sys.argv[1]))
