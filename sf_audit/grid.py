"""Full-panel trade eligibility diagnostic. Does not publish proxy returns as corrected returns."""
from pathlib import Path
import json,pandas as pd,numpy as np
import replay as r
def run(out,N,D,P,G,rs):
    r.D=D;r.A=P;r.G=G;r.names=N;r.ix={n:i for i,n in enumerate(N)}
    r.A_original=P;r.A_filtered=r.mask_suspect(P,D,r.ix)
    assert np.array_equal(r.S[:len(D)],P[:,r.ix['SPY']])
    r.ranks={r.ds[t]:[[N[i] for i in li[:6]],set(N[i] for i in li)] for t,li in rs.items()}
    mr=pd.read_csv(out/'mrk.csv')
    r.prices.update(mr.set_index(['ticker','date']).close.to_dict())
    assert 27.0<r.prices[('MRK','2009-11-03')]<31.5
    results=[];events=[];errors=[];summary=[];details=[]
    flag_file=r.O/'total_return_exceptions.csv'
    alerts=set();hits=[]
    if flag_file.exists():
        alerts={(v.date,v.ticker) for v in pd.read_csv(flag_file).itertuples() if v.abs_bp>100}
    for m in range(1,13):
        for model in ('base','NVRED','SF'):
            try:
                # Comparison trajectories retain the prior mark only for exposure diagnostics.
                # Record every conversion; a blocked sale cannot be interpreted as a fill.
                v,notes,s,p,ck=r.replay(model,'block',anchor_month=m)
                assert all(np.isfinite(v))
                for a in notes:events.append([m,model]+a)
                n_fill=0;n_bad=0
                for row in s:
                    t=D.get_loc(row[1])
                    if not row[5]:continue
                    for n in filter(None,row[-1].split(',')):
                        k=r.ix[n]
                        n_fill+=1
                        if not np.isfinite(r.A[t,k]) or r.A[t,k]<=0 or r.closed(k,t,False):n_bad+=1
                results.append([m,model,len(s),n_fill,n_bad,sum(x[2]=='old_proxy' for x in notes),sum(x[2]=='rejected_leg' for x in notes)])
                # Main exit scenario: branch on issue identity even when a reused symbol keeps printing.
                w,notes2,signals,positions,ck2=r.replay(model,'scenario',anchor_month=m)
                for a in notes2:details.append([m,model]+a)
                dd=lambda nav:100*(nav/nav.cummax()-1).min()
                invalid=0;targets=0
                for row in signals:
                    if not row[5]:continue
                    t=D.get_loc(row[1])
                    for n in filter(None,row[-1].split(',')):
                        k=r.ix[n];targets+=1
                        invalid+=int(not np.isfinite(r.A[t,k]) or r.A[t,k]<=0 or r.closed(k,t))
                assert invalid==0
                assert not any(x[2]=='quarantine' for x in notes2)
                past=[]
                for row in positions:
                    for n in past:
                        if (row[0],n) in alerts:hits.append([row[0],n,m,model])
                    past=row[-1].split(',') if row[-1] else []
                    if not row[-1]:continue
                    d=D.get_loc(row[0])
                    for n in row[-1].split(','):
                        assert np.isfinite(r.A[d,r.ix[n]]) and not r.closed(r.ix[n],d)
                assert all(abs(sum(row[2:6])-1)<1e-8 for row in positions)
                assert not any(x[2]=='old_proxy' for x in notes2)
                assert all(np.isfinite(w))
                summary.append([m,model,100*(v.iloc[-1]**.05-1),dd(v),100*(w.iloc[-1]**.05-1),dd(w),targets,invalid,sum(x[2]=='receivable' for x in notes2),sum(x[2]=='rejected_leg' for x in notes2)])
            except Exception as e:errors.append([m,model,repr(e)])
    pd.DataFrame(results,columns='anchor model decisions target_legs invalid_legs proxy_exits blocked_legs'.split()).to_csv(out/'grid.csv',index=False)
    pd.DataFrame(events,columns='anchor model date ticker action weight prior_close mark date_ref'.split()).to_csv(out/'grid_events.csv',index=False)
    pd.DataFrame(errors,columns=['anchor','model','exception']).to_csv(out/'grid_errors.csv',index=False)
    pd.DataFrame(summary,columns='anchor model block_cagr block_dd scenario_cagr scenario_dd target_legs invalid_legs claims rejects'.split()).to_csv(out/'settled_grid.csv',index=False)
    pd.DataFrame(details,columns='anchor model date ticker action weight prior_close mark date_ref'.split()).to_csv(out/'settlements.csv',index=False)
    if alerts:
        df=pd.DataFrame(hits,columns=['date','ticker','anchor','model']).sort_values(['date','ticker','anchor','model'])
        df.to_csv(r.O/'grid_price_flags.csv',index=False)
        print('GRID_FLAGS',len(df),df.groupby(['date','ticker']).size().to_dict())
    print('GRID',len(results),'errors',errors,'exits',sorted(set(x[3] for x in events)))
    return errors
