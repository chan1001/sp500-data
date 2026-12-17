"""Dec formation checks of the benchmark quote, subject-company uncertainties and execution delay."""
from pathlib import Path
import sys
import numpy as np,pandas as pd
from sector_replay import mappings,install,r,E
def run(db):
    books,book=mappings()
    book.to_csv(E/'basket_changes.csv',index=False)
    etf=pd.read_csv(E/'etf_history.csv');dec=pd.read_csv(E/'groups.csv')
    follow=[]
    for t in dec.merge(pd.read_csv(E/'early_keys.csv'),on=['date','ticker'],validate='one_to_one').itertuples():
        match=etf[(etf.ticker==t.ticker)&(etf.filingDate>=t.date)].sort_values('filingDate').iloc[0]
        follow.append([t.date,t.ticker,t.sector,match.filingDate,match.reportDate,match.sector,match.sector==t.sector])
    z=pd.DataFrame(follow,columns='formation ticker proxy later_filing portfolio_date fund_sector agrees'.split())
    z.to_csv(E/'proxy_followup.csv',index=False)
    assert z.agrees.all()
    st=r.sec.copy()
    original=r.annual_list
    install(db,books)
    dated=r.annual_list
    m=r.D.get_loc('2009-07-16')
    i=r.D.get_loc('2006-12-11')
    sc=r.S.copy()
    def setspy(price):
        r.S=sc.copy()
        r.S[m]*=price/93.11000061035156
        r.ma=pd.Series(r.S).rolling(200).mean().values
        r.fast=pd.Series(r.S).rolling(50).mean().values
    def change(t):
        def wrapper(j):
            if r.ds[j]==t:
                r.sec=st
                return original(j)
            return dated(j)
        return wrapper
    def measure(label,mod,case,ref,out,lag=2):
        v,notes,sg,pos,c=case
        w,_,orig,_,_=ref
        out.append([mod,label,lag,100*(v.iloc[-1]**.05-1),100*(v/v.cummax()-1).min(),100*(v.iloc[-1]**.05-w.iloc[-1]**.05),
            100*(v/w-1).abs().max(),sg==orig])
    rows=[]
    orig_df=pd.read_csv(E/'replay.csv').query('anchor==12').set_index('model')
    for mod in ('base','NVRED','SF'):
        setspy(93.11000061035156);r.annual_list=dated
        ref=r.replay(mod,'scenario')
        assert abs(100*(ref[0].iloc[-1]**.05-1)-orig_df.loc[mod].cagr)<1e-9
        if mod=='SF':
            for day in book.loc[book.changed&book.date.str.contains('-12-'),'date']:
                r.annual_list=change(day)
                measure('revert_'+day,mod,r.replay(mod,'scenario'),ref,rows)
            r.annual_list=dated
            for lag in (1,2,5):
                q=r.replay(mod,'scenario',lag=lag,epw=0.)
                measure('EP_zero_warrant',mod,q,ref,rows,lag)
            # Hold all old labels and update eligibility only. Checks that the observed
            # December result difference really is attributable to the sector overlay.
            r.annual_list=original;r.sec=st
            old=r.replay(mod,'scenario')
            assert abs(100*(old[0].iloc[-1]**.05-1)-orig_df.loc[mod].scenario_cagr)<1e-9
            measure('all_static',mod,old,ref,rows)
        r.annual_list=dated
        for price in (94.12,94.16):
            setspy(price)
            measure('SPY_'+str(price),mod,r.replay(mod,'scenario'),ref,rows)
        setspy(93.11000061035156)
        # One-day ambiguity: preserve the panel price on both neighboring sessions.
        k=r.ix['ATI']
        saved=r.A_filtered[i,k]
        gap=pd.read_csv(E/'stooq_held.csv').query('ticker=="ATI"').iloc[0]
        r.A_filtered[i,k]=r.A_filtered[i-1,k]*(1+gap.other_bps/1e4)
        r.rsi.cache_clear()
        measure('ATI_alt',mod,r.replay(mod,'scenario'),ref,rows)
        r.A_filtered[i,k]=saved;r.rsi.cache_clear()
    z=pd.DataFrame(rows,columns='model intervention lag cagr max_dd delta_pp peak_relative_gap_pct orders_equal'.split())
    z.to_csv(E/'robustness.csv',index=False)
    print(z[z.model=='SF'].round(5).to_string(index=False))
if __name__=='__main__':run(Path(sys.argv[1]))
