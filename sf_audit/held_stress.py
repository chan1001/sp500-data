"""Shock the 12 identified holding-day differences in the baseline basket.
Fixed pools, source comparison only. Use neither substitutions nor future holdings in real signals.
"""
import numpy as np,pandas as pd
import replay as r
x=pd.read_csv(r.O/'total_return_exceptions.csv')
x=x[x.SF_held].sort_values('date')
assert len(x)==12
recheck=pd.read_csv(r.O/'holding_rechecks.csv')
assert len(x.merge(recheck,on=['ticker','date'],validate='one_to_one'))==12
assert recheck.archive_minus_panel_price_bp.abs().max()<1.11
y=pd.read_csv(r.O/'rank_witness.csv')
flags=pd.read_csv(r.O/'total_return_exceptions.csv')
pool=pd.read_csv(r.F/'basket.csv')
expected=set()
for row in pool.itertuples():
    last=pd.Timestamp(row.date).to_period('M')
    picks=(row.top6+','+row.b3).split(',')
    q=flags.loc[(flags.abs_bp>100)&flags.ticker.isin(picks)&(flags.date<=row.date)&(flags.date.str.slice(0,7)>str(last-12))]
    expected.update(zip(q.ticker,q.date))
assert expected==set(zip(y.ticker,y.date)) and len(y)==len(expected)
assert y.december_affected.sum()==10
other=pd.read_csv(r.O/'held_witness.csv')
h=pd.read_csv(r.O/'grid_price_flags.csv').groupby(['ticker','date']).size().rename('n').reset_index()
u=h.merge(other,how='outer',validate='one_to_one',on=['ticker','date'])
assert (u.n==u.paths).all() and (u.absolute_gap_vs_panel_price_bp<1.51).all()
print('WINDOWS',len(y),'EXPOSED',len(u),'OBSERVATIONS',u.n.sum())
raw=r.A_filtered.copy()
shocked=raw.copy()
for row in x.itertuples():
    t=r.D.get_loc(row.date);k=r.ix[row.ticker]
    assert abs((raw[t,k]/raw[t-1,k]-1)*1e4-row.ours_bp)<1e-5
    factor=(1+row.av_bp/10000)/(1+row.ours_bp/10000)
    shocked[t:,k]*=factor
results=[]
for name in ['base','NVRED','SF']:
    r.A_filtered=raw
    v,n,s,p,bc=r.replay(name,'scenario')
    r.A_filtered=shocked
    w,nn,ss,pp,ck=r.replay(name,'scenario')
    def targets(rows):return [i[:6]+[i[-1]] for i in rows]
    results.append([name,targets(s)!=targets(ss),r.metrics(v)[0],r.metrics(w)[0],r.metrics(w)[0]-r.metrics(v)[0],r.metrics(v)[1],r.metrics(w)[1],100*(w/v-1).abs().max()])
out=pd.DataFrame(results,columns="model action_changes reference_cagr av_cagr difference_pp reference_maxdd av_maxdd peak_abs_deviation_pct".split())
out.to_csv(r.O/'held_stress.csv',index=False)
print('ALT_RETURNS',out.to_string(index=False))
