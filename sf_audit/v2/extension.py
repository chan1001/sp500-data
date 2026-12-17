"""Verify the two December-formation baskets through the last audited partial year."""
from pathlib import Path
import sys
import pandas as pd,numpy as np
from sector_replay import r,install,mappings,E

def run(db):
    calendar=r.D
    metal=r.G
    books,_=mappings()
    install(db,books)
    assert len(metal)==len(calendar) and np.isfinite(metal[r.start:]).all()
    assert r.D[-1]==pd.Timestamp('2025-12-31') and calendar[-1]==pd.Timestamp('2026-12-15')
    assert len(r.b)==241
    tail=r.b.reindex(columns=r.names).to_numpy()[1:]*r.A_original[-1]
    # The bridge is pinned by the original 28-input manifest. No synthetic price on a missing day.
    for name in set(r.anchor.loc['2025-12-31','top6'].split(',')+['SPY','GLD']):
        assert name in r.b and (name=='GLD' or name in r.ix)
    r.A_original=np.vstack([r.A_original,tail])
    r.D=calendar
    r.A_filtered=r.mask_suspect(r.A_original,calendar,r.ix)
    r.A=r.A_filtered
    r.G=metal
    assert np.allclose(r.S,r.A_filtered[:,r.ix['SPY']],rtol=0,atol=1e-9)
    prior=pd.read_csv(E/'replay.csv').query('anchor==12').set_index('model')
    cks=[];turn=[]
    for scenario in ['base','NVRED','SF']:
        v,notes,s,p,checks=r.replay(scenario,'scenario')
        assert len(checks)==504 and len(v)==len(p)+1 and v.index[-1]==calendar[-1]
        assert np.isfinite(v).all() and (v>0).all()
        assert not any(t[2]=='quarantine' for t in notes)
        for row in checks:
            d,slot,on,lock,selected,names,missing,vol=row
            invalid=[k for k in missing.split(',') if k and not r.closed(r.ix[k],calendar.get_loc(d))]
            assert not invalid
            cks.append([scenario,d,slot,on,lock,selected,names,missing,vol,len(invalid)])
        for row in p:
            d=row[0]
            assert abs(sum(row[2:6])-1)<1e-8
            for n in filter(None,row[-1].split(',')):
                j=calendar.get_loc(d)
                assert not r.closed(r.ix[n],j) and np.isfinite(r.A[j,r.ix[n]])
        insample,dd,new,dd_new=r.metrics(v)
        assert abs(insample-prior.loc[scenario,'cagr'])<1e-9
        assert abs(dd-prior.loc[scenario,'max_drawdown'])<1e-9
        ext=[z for z in notes if z[0]>'2025-12-31']
        turn.append([scenario,insample,dd,new,dd_new,len(checks),sum(bool(t[6]) for t in checks),
           sum(t[2]=='receivable' for t in ext),sum(t[2]=='scenario_receipt' for t in ext)])
    a=pd.DataFrame(cks,columns='model date slot on lock selected candidates missing_already_closed volatility unexplained'.split())
    a.to_csv(E/'extension_baskets.csv',index=False)
    out=pd.DataFrame(turn,columns='model cagr_2006_2025 dd_2006_2025 return_2026_partial dd_2026_partial checks with_closed claims_2026 receipts_2026'.split())
    out.to_csv(E/'extension.csv',index=False)
    print(out.to_string(index=False))
if __name__=='__main__':run(Path(sys.argv[1]))
