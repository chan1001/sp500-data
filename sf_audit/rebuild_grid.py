"""Check original archive and regenerate the 36 simulations using frozen data."""
from pathlib import Path
import hashlib,shutil,sys
from tempfile import TemporaryDirectory
import numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parent
REPO=ROOT.parent
sys.path.insert(0,str(REPO/'tools'))
from pqm_mirror_unpack import unpack
from pqm_signal_lab_sl04a import load
import replay as r
from grid import run as grid
def mirror(dest):
    dest.mkdir(parents=True,exist_ok=False)
    rows=(REPO/'lab18/v1/price.sha').read_text().splitlines()
    if len(rows)!=6:raise ValueError('wrong mirror part count')
    with (dest/'input.zip').open('xb') as output:
        for line in rows:
            expected,name=line.split()
            if Path(name).parent!=Path('lab18/v1/price'):raise ValueError('bad part')
            with (REPO/name).open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=expected:raise ValueError(name)
                f.seek(0);shutil.copyfileobj(f,output)
    unpack(dest/'input.zip',dest,dest/'verified')
    (dest/'input.zip').unlink()
def rankcheck(N,D,P,M):
    U=np.zeros_like(P,dtype=bool)
    U[D.get_indexer(M.date),M.col_id]=True
    E=np.flatnonzero(U.any(axis=1))
    lookup={n:i for i,n in enumerate(N)}
    mask=r.mask_suspect(P,D,lookup)
    cuts=pd.read_csv(ROOT/'identity_rules.csv',parse_dates=['start'])
    old={};issues=[];calls=[]
    for h,t in enumerate(E):
        if D[t].year<2004:continue
        j=E[h-12];pool=np.flatnonzero(U[t])
        def rank(pr,filter_):
            ok=np.isfinite(pr[t-149:t+1]).all(0)&np.isfinite(pr[j])
            if filter_:
                for row in cuts.itertuples():
                    if D[j]<row.start<=D[t]:ok[lookup[row.ticker]]=False
            return sorted([int(k) for k in pool if ok[k]],key=lambda k:-pr[t,k]/pr[j,k])
        a=rank(P,False); b=rank(mask,True);old[t]=a
        def selected(li):
            ind={}
            for k in li:
                ind.setdefault(r.sec.get(N[k],N[k]),k)
                if len(ind)==3:break
            return [N[k] for k in li[:6]+list(ind.values())]
        if D[t].year<2005:continue
        z=selected(a);new=selected(b)
        assert z[:6]==r.anchor.loc[r.ds[t]].top6.split(',') and z[6:]==r.anchor.loc[r.ds[t]].b3.split(',')
        calls.append([r.ds[t],len(pool),len(a),len(b),z[:6]!=new[:6],z[6:]!=new[6:]])
        for k in sorted(set(a)-set(b)):
            issues.append([r.ds[t],N[k],a.index(k)+1,N[k] in z,','.join(z),','.join(new)])
    pd.DataFrame(issues,columns='date ticker rank originally_selected original cleaned'.split()).to_csv(r.O/'rank_review.csv',index=False)
    table=pd.DataFrame(calls,columns='date pool original clean top6_change b3_change'.split())
    table.to_csv(r.O/'rank_stability.csv',index=False)
    print('RANK',len(issues),table.iloc[:,:].drop(columns='date').sum().to_dict(),table[table.top6_change|table.b3_change].to_string(index=False))
    return old
def rerun(db,out):
    D,N,P,S,M,H=load(db)
    rank=rankcheck(N,D,P,M)
    shutil.copyfile(r.F/'mrk.csv',out/'mrk.csv')
    err=grid(out,N,D,P,r.z['gold'],rank)
    if err:raise ValueError(err)
    for v in ['settled_grid','settlements']:
        pd.testing.assert_frame_equal(pd.read_csv(r.F/(v+'.csv')),pd.read_csv(out/(v+'.csv')),check_exact=False,atol=1e-9,rtol=1e-10)
    print('GRID_REPRODUCED',len(pd.read_csv(out/'settled_grid.csv')))
if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        out=Path(tmp)
        if len(sys.argv)>1:db=Path(sys.argv[1])
        else:
            db=out/'db'
            mirror(db)
        rerun(db,out)
