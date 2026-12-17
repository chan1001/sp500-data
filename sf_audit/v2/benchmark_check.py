"""Change only SPY trigger levels. A competing bar can have a different close convention.
Every variant reuses baseline dividend factors. The price archives are never mutated.
"""
from sector_replay import mappings,install,r,E,metrics
from panel import FRESH,digest
from pathlib import Path
import sys,numpy as np,pandas as pd,duckdb
def run(db,raw,daily):
    assert digest(daily)=='eafc00e4f98999e5eb2257a8c71f75aed7e6a41f430bc4cea6000377c5353646'
    assert digest(raw)==FRESH
    install(db,mappings()[0])
    with duckdb.connect() as con:
        con.read_parquet(str(raw)).create_view('p')
        a=con.sql("""select date,close from p where ticker='SPY' and date>='2000-01-01' order by date""").df()
    a.date=pd.to_datetime(a.date).dt.strftime('%Y-%m-%d')
    d=pd.read_csv(daily)
    d['date']=d.timestamp.str[:10]
    z=a.merge(d[['date','close']],on='date',validate='one_to_one').sort_values('date')
    assert len(z)==6467 and z.date.min()=='2000-01-03' and z.date.max()=='2025-10-21'
    assert (z.close_y>0).all()
    clear=pd.read_csv(E/'clearing_flags.csv').query('ticker=="SPY"')
    assert len(clear)==6
    original=r.S.copy()
    def feed(level):
        r.S=level.copy()
        r.ma=pd.Series(r.S).rolling(200).mean().values
        r.fast=pd.Series(r.S).rolling(50).mean().values
    full=original.copy()
    full[r.D.get_indexer(pd.to_datetime(z.date))]*=(z.close_y/z.close_x).to_numpy()
    assert (r.D.get_indexer(pd.to_datetime(z.date))>=0).all()
    f=original.copy()
    f[r.D.get_indexer(pd.to_datetime(clear.date))]*=(clear.reference/clear.close).to_numpy()
    result=[]
    ref=pd.read_csv(E/'replay.csv').set_index(['anchor','model'])
    for m,mod in ref.index:
        feed(original)
        v,n,s,_,_=r.replay(mod,'scenario',anchor_month=m)
        baseline,dd=metrics(v)
        assert abs(baseline-ref.loc[(m,mod),'cagr'])<1e-9
        def actions(signals):return {u[1]:u for u in signals}
        old=actions(s)
        for tag,arr in [('OTHER_CLOSE_BAR',full),('CLEARING_OUTLIERS',f)]:
            feed(arr)
            w,b,signals,_,_=r.replay(mod,'scenario',anchor_month=m)
            assert not any(t[2]=='quarantine' for t in b)
            new=actions(signals)
            diff=[k for k in sorted(set(old)|set(new)) if old.get(k)!=new.get(k)]
            val,dr=metrics(w)
            result.append([m,mod,tag,val,dr,val-baseline,dr-dd,len(diff),diff[0] if diff else ''])
    out=pd.DataFrame(result,columns='anchor model stress cagr max_dd change_pp dd_change_pp different_signal_days first_difference'.split())
    out.to_csv(E/'benchmark_stress.csv',index=False,float_format='%.10f')
    print(out[out.anchor==12].to_string(index=False))
    print(out.groupby('stress').agg(changed=('different_signal_days',lambda a:(a>0).sum()),worst=('change_pp','min'),best=('change_pp','max')))
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
