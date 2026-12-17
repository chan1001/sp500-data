"""Test the two disputed close levels across the 36 frozen paths using fixed adjacent levels."""
from sector_replay import mappings,install,r,E,metrics
from pathlib import Path
import sys,numpy as np,pandas as pd
def run(db):
    install(db,mappings()[0])
    expected=pd.read_csv(E/'replay.csv').set_index(['anchor','model'])
    spy=r.S.copy()
    i=r.D.get_loc('2006-12-11')
    j=r.D.get_loc('2009-07-16')
    k=r.ix['ATI']
    x=r.A_filtered[i,k]
    g=pd.read_csv(E/'stooq_held.csv').query('ticker=="ATI"').iloc[0]
    out=[]
    def setspy(price):
        r.S=spy.copy()
        r.S[j]*=price/93.11000061035156
        r.ma=pd.Series(r.S).rolling(200).mean().values
        r.fast=pd.Series(r.S).rolling(50).mean().values
    def trial(code,m,mod,ref):
        v,_,signals,_,_=r.replay(mod,'scenario',anchor_month=m)
        original=ref[0]
        out.append([m,mod,code,metrics(v)[0]-metrics(original)[0],metrics(v)[1]-metrics(original)[1],100*(v/original-1).abs().max(),signals==ref[2]])
    for m,mod in expected.index:
        ref=r.replay(mod,'scenario',anchor_month=m)
        assert abs(metrics(ref[0])[0]-expected.loc[(m,mod),'cagr'])<1e-9
        setspy(94.12)
        trial('SPY_94.12',m,mod,ref)
        setspy(93.11000061035156)
        r.A_filtered[i,k]=r.A_filtered[i-1,k]*(1+g.other_bps/1e4)
        r.rsi.cache_clear()
        trial('ATI_alternative',m,mod,ref)
        r.A_filtered[i,k]=x
        r.rsi.cache_clear()
    z=pd.DataFrame(out,columns='anchor model intervention delta_cagr_pp delta_dd_pp peak_relative_gap_pct same_instructions'.split())
    z.to_csv(E/'close_stress.csv',index=False)
    print(z.groupby('intervention').agg(peak=('peak_relative_gap_pct','max'),same=('same_instructions','sum'),max_delta=('delta_cagr_pp',lambda a:a.abs().max())))
if __name__=='__main__': run(Path(sys.argv[1]))
