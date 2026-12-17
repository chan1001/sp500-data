"""Monthly input audit and executable corrections. Run after replay.py."""
import sys
from pathlib import Path
import json
import numpy as np, pandas as pd
import replay as r
from guard import decide,risk,observed,execution_check,claim,effective_exits
from collections import Counter
root=r.ROOT
def sheets(f,o,fn=risk):
    o.mkdir(exist_ok=True,parents=True)
    gaps=pd.read_csv(f/'all_gaps.csv')
    miss=gaps[~gaps.has_px].copy()
    refs=pd.read_csv(root/'universe_sources.csv')
    assert len(miss)==148 and miss.ticker.nunique()==81 and set(refs.ticker)==set(miss.ticker)
    assert (miss.last_px<miss.date).all()
    tagged=miss.rename(columns={'source':'quote_vendor'}).merge(refs,on='ticker',validate='many_to_one')
    tagged['instruction']='BLOCK_OLD_INSTRUMENT_NO_IMPUTATION'
    tagged.to_csv(o/'missing_audit.csv',index=False)
    ov=pd.read_csv(root/'overrides.csv').fillna('')
    patch=[]
    for row in ov.itertuples(index=False):
        if row.reason=='IDENTITY':continue
        stop=row.until_exclusive or '2026-12-16'
        for date in r.ds:
            if row.from_date<=date<stop:
                if row.ticker=='TECH' and date>row.from_date:continue
                if (row.ticker,date) not in r.prices and row.ticker!='TECH' and row.ticker!='BIIB':continue
                old=bool(((gaps.date==date)&(gaps.ticker==row.ticker)).any())
                spot=pd.read_csv(f/'spot_flags.csv')
                quote=r.prices.get((row.ticker,date))
                if quote is None:quote=float(spot[(spot.ticker==row.ticker)&(spot.date==date)].iloc[0].close)
                patch.append([row.ticker,date,row.reason,quote,old,row.source])
    patches=pd.DataFrame(patch,columns='ticker date reason raw_close already_blocked source'.split())
    patches.to_csv(o/'stale_rows.csv',index=False)
    keep=tagged[['ticker','date','event_class','source']].copy()
    carry=gaps[gaps.has_px][['ticker','date']].copy()
    carry['event_class']='SOURCE_NO_TRADE';carry['source']='frozen no_trade_days.csv'
    combined=pd.concat([keep,carry,patches.rename(columns={'reason':'event_class'})[list(keep.columns)]],ignore_index=True)
    combined.drop_duplicates(['ticker','date'],keep='last').sort_values(['date','ticker']).to_csv(o/'blocked_dates.csv',index=False)
    checks=[];summ=[];prior={}
    for t in r.me[r.me>=r.start]:
        day=r.ds[t]
        if r.D[t].month==12:
            anchor=t;bs=r.baskets(r.annual_list(t));groups={i:{r.names[k]:w/6 for k,w in b.items()} for i,b in enumerate(bs)}
        hist={n:r.A[t-149:t+1,r.ix[n]].tolist() for m in groups.values() for n in m}
        # This is retrospective event adjudication, not a publication timestamp simulation.
        gone={n for n in hist if r.closed(r.ix[n],t)}
        if t==r.start:
            inputs=pd.read_csv(o/'monthly_input.csv').set_index(['date','mode'])
        row=inputs.loc[(day,0)];on=bool(row.on);mode=int(row.lock)
        oldmissing=[];reasons=[]
        for group,base in groups.items():
            bad=sorted(n for n in base if not observed(hist,n))
            assert ','.join(bad)==str(inputs.loc[(day,group)].fillna('').missing)
            oldmissing.append(bool(bad))
            if bad:reasons.extend(bad)
        new,target,unsettled=decide(hist,groups,prior,gone,day,on,mode,True,fn=fn)
        assert all(x['ready'] for x in new.values()) and not set(target)&gone
        for group,base in groups.items():
            state=new[group];u={n:w for n,w in base.items() if n not in gone}
            oldvol=inputs.loc[(day,group)].legacy_vol
            assert set(u)==set(state['stock_state']) and abs(sum(u.values())+state['vacant']-1)<1e-10
            if not state['removed']: assert abs(oldvol-state['vol'])<1e-11
            if oldmissing[group]:
                try:fn(hist,base,{})
                except ValueError:pass
                else:
                    if fn is not risk:raise AssertionError('upstream did not reject incomplete history')
            checks.append([day,group,int(on),mode,','.join(base),oldmissing[group],','.join(state['removed']),state['ready'],state['vacant'],oldvol,state['vol']])
        prior=new
        cat='OK' if not any(oldmissing) else 'OFF' if not on else 'ACTIVE' if oldmissing[mode] else 'STANDBY'
        summ.append([day,cat,','.join(sorted(set(reasons))),','.join(sorted(gone)),sum(target.values())])
    z=pd.DataFrame(checks,columns='date group on mode members old_failure removed ready released_weight original_research_vol new_vol'.split())
    m=pd.DataFrame(summ,columns='date category missing removed nominal_before_rsi'.split())
    assert len(z)==504 and z.ready.sum()==504 and z.old_failure.sum()==90
    assert m.category.value_counts().to_dict()=={'OK':180,'STANDBY':46,'ACTIVE':16,'OFF':10}
    m.to_csv(o/'months.csv',index=False);z.to_csv(o/'checks.csv',index=False)
    # All other anchor months are explicitly a lifecycle check, not certified P&Ls.
    ev=pd.read_csv(f/'all_anchors.csv')
    assert not ev.resumed.any()
    reports=[]
    for row in ev.itertuples(index=False):
        e=r.events[row.ticker];assert row.missing==e['block_from']
        # Verify stale quotes cannot authorize an invalid old-share purchase or sale.
        for q in [1,-1]:
            ok,no=execution_check({row.ticker:q},{row.ticker:r.prices[(row.ticker,row.last)]},set(),{row.ticker})
            assert not ok and row.ticker in no
        entitlement=claim(e,1)
        reports.append([row.anchor,row.ticker,row.last,row.missing,row.r3a,row.top6,entitlement['cash_due'],e['security'],e['ratio'],e['warrants'],e['source']])
    pd.DataFrame(reports,columns='anchor ticker last block_from r3a top6 cash_due successor shares_due warrants_due source'.split()).to_csv(o/'other_anchors.csv',index=False)
    print(m.category.value_counts().to_dict(),z.old_failure.sum(),z.ready.sum(),len(ev),ev.ticker.nunique())
    print('extra priced exclusions',len(patches[~patches.already_blocked]),'incl outside membership')
    dt=pd.read_csv(f/'denominators.csv')
    dt=dt[(dt.date>='2005')&(dt.date<'2025')].copy()
    dt['assessment']=np.select([dt.reason=='end',dt.den<dt.first_quote],['EVENT_AT_ENDPOINT','BEFORE_FIRST_OBSERVATION'],'HISTORY_OR_IDENTITY_REVIEW')
    assert len(dt)==659
    dt.to_csv(o/'rank_exclusions.csv',index=False)
    spy=pd.read_csv(f/'edge_quotes.csv').query("ticker=='SPY'").set_index('date')
    assert round(spy.at['2020-03-11','close'],2)==274.36 and round(spy.at['2020-03-12','close'],2)==248.11
    summ=pd.read_csv(o/'metrics.csv').query('case=="old"').set_index('model')
    for model,cagr,ytd in [('base',23.05133496,7.70474657),('NVRED',27.39467326,12.56878766),('SF',25.59758515,29.87434211)]:
        assert abs(summ.at[model,'cagr_pct']-cagr)<1e-7
        assert abs(summ.at[model,'ytd_pct']-ytd)<.01
        daily=pd.read_csv(o/(model+'_scenario_positions.csv')).fillna('')
        assert (daily[['stocks','gold','cash','receivable']].sum(axis=1)-1).abs().max()<1e-9
        for rec in daily.itertuples():
            for n in rec.securities.split(',') if rec.securities else []:
                assert n not in r.events or rec.date<r.events[n]['block_from']
        assert daily.nav.iloc[-1]>0 and daily.receivable.min()>=0
    return m,z
if __name__=='__main__':sheets(r.F,r.O)
