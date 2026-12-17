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
assert len(y)==48 and y.december_affected.sum()==10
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
