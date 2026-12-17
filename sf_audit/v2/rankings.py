"""Extract actually used month-end candidate prefixes after the original masks."""
from pathlib import Path
import sys
import numpy as np,pandas as pd
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from rebuild_grid import load,r
def get(db):
    D,N,P,S,M,H=load(db)
    lookup={n:i for i,n in enumerate(N)}
    masked=r.mask_suspect(P,D,lookup)
    cuts=pd.read_csv(HERE.parent/'identity_rules.csv',parse_dates=['start'])
    ends=M.groupby('date').col_id.apply(list)
    rows=[];hist={}
    for j,(date,pool) in enumerate(ends.items()):
        if date.year<2004:continue
        t=D.get_loc(date)
        prior=ends.index[j-12]
        d=D.get_loc(prior)
        ok=np.isfinite(masked[d])&np.isfinite(masked[t-149:t+1]).all(axis=0)
        for a in cuts.itertuples():
            if prior<a.start<=date:ok[lookup[a.ticker]]=False
        keys=[k for k in pool if ok[k]]
        order=sorted(keys,key=lambda k:-masked[t,k]/masked[d,k])
        hist[r.ds[t]]=[[N[k] for k in order[:6]],set(N[k] for k in order)]
        if date.year>=2005:
            assert hist[r.ds[t]][0]==r.anchor.loc[r.ds[t]].top6.split(',')
            for pos,k in enumerate(order[:25],1):
                rows.append([r.ds[t],pos,N[k],masked[t,k]/masked[d,k],r.sec[N[k]]])
    top=pd.DataFrame(rows,columns=['date','rank','ticker','relative','old_sector'])
    return top,hist,D,N,P,masked
if __name__=='__main__':
    data=get(Path(sys.argv[1]))[0]
    print('RANKS',data.shape,data.ticker.nunique())
    data.to_csv(HERE/'evidence'/'leaders.csv',index=False,float_format='%.12f')
