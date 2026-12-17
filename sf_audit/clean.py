"""Non-destructive eligibility mask. Dates are regular US close dates.
Input DataFrame columns: ticker (the frozen issue label), date, close, adj_close.
The output never grants entry just because it has a price: an external PIT
universe, listing venue, membership and execution checks remain necessary.
"""
import pandas as pd
import numpy as np
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def corroborated(root=ROOT):
    x=pd.read_csv(root/'verified_activity.csv')
    valid=(x.witness_volume>0)|((x.witness_market=='issuer_first_regular_close')&(x.ticker=='AET-201811'))
    assert len(x)==39 and valid.all() and not x.duplicated(['ticker','date']).any()
    assert ((x.witness_close/x.scale-x.raw_close).abs()<=.0051).all()
    return x
def screen(data,root=ROOT):
    need={'ticker','date','close','adj_close'}
    if not need<=set(data):raise ValueError('expected date, issue label, close and adj_close')
    if set(data)&{'status','security_id','eligible_close','signal_close','price_pass'}:raise ValueError('already screened')
    z=data.copy().reset_index(drop=True)
    z['date']=pd.to_datetime(z.date,errors='raise').dt.strftime('%Y-%m-%d')
    if z.ticker.isna().any() or z.date.isna().any() or z.duplicated(['ticker','date']).any():raise ValueError('missing or duplicated key')
    if (z.date<'2000-01-01').any() or (z.date>'2026-12-15').any():raise ValueError('outside historical review')
    z['status']='OBSERVED'
    z['security_id']=z.ticker
    bad=~(np.isfinite(z.close)&np.isfinite(z.adj_close)&(z.close>0)&(z.adj_close>0))
    z.loc[bad,'status']='INVALID_OR_MISSING'
    if 'source' in z:z.loc[z.source=='carried-patch','status']='NON_TRADE'
    if 'volume' in z:z.loc[(z.volume==0)&~bad,'status']='REVIEW_ZERO_VOLUME'
    def keys(f):return pd.MultiIndex.from_frame(f[['ticker','date']])
    banned=pd.read_csv(root/'results'/'blocked_dates.csv')
    idx=keys(z)
    flags=pd.read_csv(root/'checks'/'spot_flags.csv')
    z.loc[idx.isin(keys(flags.loc[flags.volume==0]))&~bad,'status']='REVIEW_ZERO_VOLUME'
    mask=idx.isin(keys(banned))
    z.loc[mask,'status']=banned.set_index(['ticker','date']).event_class.reindex(idx[mask]).to_numpy()
    # A claim or a quote on another venue is not a regular close of the original asset.
    for x in pd.read_csv(root/'overrides.csv').fillna('').itertuples():
        sel=(z.ticker==x.ticker)&(z.date>=x.from_date)
        if x.reason=='SUSPENDED':
            z.loc[sel&(z.date<x.until_exclusive),'status']='SUSPENDED'
            z.loc[sel&(z.date>=x.until_exclusive),'status']='OTC_REVIEW'
        elif x.reason=='IDENTITY':
            z.loc[sel,'security_id']=x.ticker+'@2013-07-11'
            z.loc[sel&(z.date=='2013-07-11'),'status']='WHEN_ISSUED_REVIEW'
        else:
            if x.until_exclusive:sel &= z.date<x.until_exclusive
            z.loc[sel,'status']=x.reason
    events=pd.read_csv(root/'events.csv')
    exits=events.loc[events.ticker!='S-202004'].set_index('ticker').block_from.to_dict()
    ex=z.ticker.map(exits).fillna('9999-12-31')
    z.loc[z.date>=ex,'status']='CANCELLED_OLD_ISSUE'
    witnesses=corroborated(root).set_index(['ticker','date'])
    trusted=witnesses.raw_close.reindex(idx).values
    matched=(z.status=='REVIEW_ZERO_VOLUME') & np.isfinite(trusted) & (abs(z.close-trusted)<.00001)
    z.loc[matched,'status']='CORROBORATED_CLOSE'
    # Preserve raw zero volume. The witness shows trading took place, not capacity or fill size.
    cuts=pd.read_csv(root/'identity_rules.csv')
    for t in cuts.itertuples():
        hit=(z.ticker==t.ticker)&(z.date>=t.start)
        z.loc[hit,'security_id']=t.ticker+'@'+t.start
    z['price_pass']=z.status.isin(['OBSERVED','CORROBORATED_CLOSE'])
    z['eligible_close']=z.close.where(z.price_pass)
    z['signal_close']=z.adj_close.where(z.price_pass)
    return z
def build(root=ROOT):
    f=root/'checks';o=root/'results'
    frames=[pd.read_csv(f/v) for v in ('edge_quotes.csv','spot_flags.csv','prices_near_exit.csv','bridge.csv')]
    # Order of precedence: observed source rows with volume, then local close extracts.
    x=pd.concat(frames,ignore_index=True)
    for col in ('close','adj_close'):
        dup=x.groupby(['ticker','date'])[col].agg(['max','min'])
        if ((dup['max']-dup['min']).abs()>1e-5).any():raise ValueError('quote disagreement')
    x=x.drop_duplicates(['ticker','date'])
    y=screen(x,root)
    y[['ticker','date','security_id','close','eligible_close','status']].sort_values(['ticker','date']).to_csv(o/'filtered_sample.csv',index=False)
    zero=y[(y.volume==0)&(y.status=='REVIEW_ZERO_VOLUME')]
    zero[['ticker','date','close','source','status']].to_csv(o/'volume_review.csv',index=False)
    flag=pd.read_csv(f/'spot_flags.csv')
    jump=flag[flag.ret.abs()>.35].copy()
    for model in ('base','NVRED','SF'):
        p=pd.read_csv(o/(model+'_scenario_positions.csv')).fillna('')
        held=dict(zip(p.date,p.securities.shift(1,fill_value='')))
        jump[model+'_exposure']=[n in held[d].split(',') if d in held else None for n,d in zip(jump.ticker,jump.date)]
    jump.to_csv(o/'large_moves.csv',index=False)
    assert (jump.loc[jump.SF_exposure==True].ticker.tolist()==['THC'])
    assert (y.loc[~y.price_pass,'eligible_close'].isna()).all()
    assert len(zero)==3
    assert len(y[y.status=='CORROBORATED_CLOSE'])==39
    print('review_zero_volume',len(zero),'jumps',len(jump))
if __name__=='__main__':build()
