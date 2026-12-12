"""Historical diagnostic by default. Forward mode computes statistics only."""
import hashlib,json,itertools,sys
from pathlib import Path
import pandas as pd,numpy as np
D=Path('lab28')
lock=D/'lock.json'
assert hashlib.sha256(lock.read_bytes()).hexdigest()=='7dd67912f3c910a30913b87b77744cb7648a5a5811498d1c631ad02c8cf3e3a7'
L=json.loads(lock.read_text())

def holm(p):
    x=np.array(p);idx=np.argsort(x)
    return np.minimum(1,np.maximum.accumulate(x[idx]*np.arange(len(p),0,-1)))[np.argsort(idx)]

def sign(x):
    # Conditional symmetry and independent block signs required.
    b=x.reshape(-1,2).sum(1)
    flips=np.array(list(itertools.product([-1,1],repeat=len(b))))
    return float(np.mean(flips@b>=b.sum()-1e-12))

def evaluate(nav,forward=False):
    start,end=(L['first'],L['last']) if forward else (2010,2025)
    assert nav.index.is_unique and nav.index.is_monotonic_increasing
    assert nav.index[0]==pd.Timestamp(f'{start-1}-12-31')
    assert nav.index[-1].year==end and nav.index[-1].month==12 and nav.index[-1].day>=29
    assert (nav.index.to_series().diff().dropna().dt.days<=7).all()
    size=nav.iloc[1:].groupby(nav.index[1:].year).size()
    assert list(size.index)==list(range(start,end+1)) and size.between(245,255).all()
    assert (nav>0).all().all() and np.isfinite(nav.values).all()
    result=[]
    for a,b in L['pairs']:
        def vector(sc):
            y=np.log(nav[a+'__'+sc]/nav[b+'__'+sc]).diff().iloc[1:]
            return y.groupby(y.index.year).sum().to_numpy()
        x=vector('primary')
        result.append(dict(pair=[a,b],mean=x.mean(),p=sign(x),first8=x[:8].mean(),last8=x[8:].mean(),
            drop_best2=np.sort(x)[:-2].mean(),loo_min=(x.sum()-x.max())/15,
            **{s:vector(s).mean() for s in L['stress']}))
    for r,p in zip(result,holm([r['p'] for r in result])):
        r['holm']=float(p)
        r['numeric_gate']=bool(p<=L['alpha'] and min(r[k] for k in ['first8','last8','drop_best2',*L['stress']])>0)
    return dict(mode='forward_requires_external_vintage_audit' if forward else 'seen_history_only',results=result)

if __name__=='__main__':
    np.testing.assert_allclose(holm([.03,.01,.09]),[.06,.03,.09])
    assert sign(np.ones(16))==1/256 and sign(np.zeros(16))==1
    old=pd.read_csv('lab24/results/path_12/nav.csv.gz',index_col=0,parse_dates=True)
    try:evaluate(old,True)
    except AssertionError:pass
    else:raise RuntimeError('history accepted as forward')
    if len(sys.argv)>1:
        print(json.dumps(evaluate(pd.read_csv(sys.argv[1],index_col=0,parse_dates=True),True),indent=2))
    else:
        (D/'paired.json').write_text(json.dumps(evaluate(old),indent=2,allow_nan=False)+'\n')
