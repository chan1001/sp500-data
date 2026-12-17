"""Research-only replay. Uses the frozen public event_refresh rules and small validated fixtures."""
from collections import Counter
from pathlib import Path
import json,sys
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parent
F=Path(sys.argv[1]) if __name__=='__main__' and len(sys.argv)>1 else ROOT/'checks'
O=Path(sys.argv[2]) if __name__=='__main__' and len(sys.argv)>2 else ROOT/'results'
O.mkdir(parents=True,exist_ok=True)
z=np.load(F/'sample.npz')
D0=pd.DatetimeIndex(z['dates']); P=z['px']; names=z['names'].tolist();ix={n:i for i,n in enumerate(names)}
br=pd.read_csv(F/'bridge.csv',parse_dates=['date'])
b=br.pivot(index='date',columns='ticker',values='adj_close')
assert b.index[0]==D0[-1] and len(b)==241 and b.index.is_unique
b=b/b.iloc[0]; D=D0.append(b.index[1:]); ds=D.strftime('%Y-%m-%d').tolist()
me=np.where(D.month[:-1]!=D.month[1:])[0]
A=np.vstack([P,b.reindex(columns=names).to_numpy()[1:]*P[-1]])
G=np.r_[z['gold'],b.GLD.values[1:]*z['gold'][-1]]
def rate(f):
    return pd.read_csv(F/f,index_col=0,parse_dates=True).iloc[:,0].dropna().reindex(D,method='ffill').to_numpy()
Y,C=rate('rates.csv'),rate('cash.csv')
anchor=pd.read_csv(F/'basket.csv').set_index('date')
sec=json.loads((F/'sectors.json').read_text())
ranks=json.loads((F/'ranks.json').read_text())
start=D.get_loc('2005-12-30')
S=A[:,ix['SPY']];fast=pd.Series(S).rolling(50).mean().values;ma=pd.Series(S).rolling(200).mean().values
events=pd.read_csv(ROOT/'events.csv',dtype=str,keep_default_na=False).set_index('ticker').to_dict('index')
prices=pd.read_csv(F/'prices_near_exit.csv').drop_duplicates(['ticker','date']).set_index(['ticker','date']).close.to_dict()
prices.update(pd.read_csv(F/'edge_quotes.csv').set_index(['ticker','date']).close.to_dict())
def mask_suspect(panel,dates,lookup):
    clean=panel.copy()
    def null(ticker,datesel):
        if ticker in lookup:clean[datesel,lookup[ticker]]=np.nan
    flags=pd.read_csv(F/'spot_flags.csv')
    from clean import corroborated
    valid=corroborated().set_index(['ticker','date']).raw_close.to_dict()
    for item in flags.loc[(flags.volume==0)|flags.nt_flag].itertuples():
        if not item.nt_flag and abs(valid.get((item.ticker,item.date),-1.)-item.close)<.00001:continue
        null(item.ticker,dates==pd.Timestamp(item.date))
    for row in pd.read_csv(ROOT/'overrides.csv').fillna('').itertuples():
        if row.reason=='IDENTITY':continue # handled as a conversion with a separate quote series
        bad=dates>=pd.Timestamp(row.from_date)
        if row.until_exclusive and row.reason!='SUSPENDED':bad&=dates<pd.Timestamp(row.until_exclusive)
        null(row.ticker,bad)
    clean[(clean<=0)|~np.isfinite(clean)]=np.nan
    if not np.isfinite(clean[:,lookup['SPY']]).all():raise ValueError('missing SPY')
    return clean
A_original=A
A_filtered=mask_suspect(A,D,ix)
def successor_quote(security,day):
    if security=='ACT':return prices[('AGN',day)]  # later AGN plc, not AGN-201503
    if security=='FCX':return 2*prices[('FCX',day)] # reverse Yahoo 2011 split
    if security=='new MRK':return prices[('MRK',day)]*30.67/prices[('MRK','2009-11-03')]
    return prices[(security,day)]
def closed(k,t,split=True):
    n=names[k]
    return n in events and (split or n!='S-202004') and ds[t]>=events[n]['block_from']
def month_hist(t):
    if ds[t] in ranks:return ranks[ds[t]]
    # In 2026 the current top six are only used to establish persistence. The 12-month
    # denominator cut and current history can only qualify the frozen names.
    a=me[me.searchsorted(t)-12]
    ok=[n for n in anchor.loc['2025-12-31','top6'].split(',') if np.isfinite(A[a,ix[n]]) and np.isfinite(A[t-149:t+1,ix[n]]).all()]
    now=pd.read_csv(F/'recent_rank.csv')
    return [now.loc[now.d==ds[t],'ticker'].tolist(),ok]
def annual_list(t):
    r=anchor.loc[ds[t]]
    return [ix[n] for n in dict.fromkeys((r.top6+','+r.b3).split(','))]
def order(t,li):
    out=li.copy();j=me.searchsorted(t);hist=[month_hist(u) for u in me[j-3:j]]
    ready=[k for k in li[:6] if all(names[k] in a[1] for a in hist)]
    chosen=sorted(ready,key=lambda k:not any(names[k] in a[0] for a in hist))
    for k,v in zip(ready,chosen):out[li.index(k)]=v
    return out
def baskets(li):
    parts={}
    for k in li:
        parts.setdefault(sec[names[k]],k)
        if len(parts)==3:break
    assert len(parts)==3
    return Counter(li[:3]+list(parts.values())),Counter(li[:6])
def rsi(t,k):
    p=A[:t+1,k];bad=np.flatnonzero(~np.isfinite(p));diff=np.diff(p[bad[-1]+1:] if len(bad) else p)
    if len(diff)<15:return 101.
    a=np.maximum(diff,0);b=abs(diff);gain=a[:14].mean();total=b[:14].mean()
    for j in range(14,len(diff)):gain=(13*gain+a[j])/14;total=(13*total+b[j])/14
    return 100*gain/total if total else 50
def overlay(t,slots,level,remove):
    good=[k for k in slots if np.isfinite(A[t-149:t+1,k]).all() and not(remove and closed(k,t))]
    h=A[t-21:t+1,good]
    v=((h[1:]/h[:-1]-1)@np.array([slots[k]/6 for k in good])).std(ddof=1)*np.sqrt(252)
    return {k:slots[k]/6*(.5 if v>level else 1)*(.5 if A[t,k]<A[t-149:t+1,k].mean() else 1) for k in good},v
def metrics(v):
    m=v.loc[:'2025'];y=v.loc['2025-12-31':]
    dd=lambda u:100*(u/u.cummax()-1).min()
    return [100*(m.iloc[-1]**.05-1),dd(m),100*(y.iloc[-1]/y.iloc[0]-1),dd(y)]
def replay(name,case='old',lag=2,fee=.001,epw=1.91,anchor_month=12):
    if case not in {'old','block','economic','identity','scenario','timing','park','hold'} or lag<1:raise ValueError('unknown case or lag')
    # old is a frozen comparator. lifecycle is a scenario, not a statement of custody dates.
    fix=case!='old';account=case in ('economic','scenario','park','timing','hold');split=case in ('identity','scenario','park','timing','hold')

    global A
    A=A_filtered if fix else A_original
    on=lock=False;down=up=last=0;peak=None;pause=0;prev={};hold={};cash=1.;gold=0.;pending=[]
    missing_inputs=[[],[]]
    nav=[1.];notes=[];signals=[];positions=[];basket_check=[];prior={}
    for t in range(D.searchsorted('2000-01-01'),len(D)-1):
        close=D[t].month!=D[t+1].month;was=on
        up=up+1 if S[t]>ma[t] else 0;down=down+1 if S[t]<.97*ma[t] else 0
        if close:on=bool(up)
        elif name!='base' and t-last>=60 and up>=3:on=True
        if down>=3:on=False
        if was and not on:last=t
        enter=on and not was; lock=on and (enter or lock) and fast[t]<=ma[t]
        if t<start:continue
        annual=close and (D[t].month==anchor_month or t==start)
        if annual:
            yearly=annual_list(t)
            if name!='base':yearly=order(t,yearly)
            cur=yearly
        elif enter and name!='base':cur=order(t,yearly)
        if close or (enter and name!='base'):
            bs=baskets(cur);risk=[]
            for i,slots in enumerate(bs):
                inv=[names[k] for k in slots if not np.isfinite(A[t-149:t+1,k]).all()]
                w,v=overlay(t,slots,.45 if name=='base' else .40,False)
                if close:
                    basket_check.append([ds[t],i,int(on),int(lock),int(i==int(lock)),','.join(names[k] for k in slots),','.join(inv),v])
                if fix:
                    missing_inputs[i]=[n for n in inv if not closed(ix[n],t,split)]
                    if missing_inputs[i]:
                        w={} # quarantined, never an actionable zero allocation
                        notes.append([ds[t],','.join(missing_inputs[i]),'quarantine',None,None,None,ds[t]])
                    else:w,_=overlay(t,slots,.45 if name=='base' else .40,split)
                risk.append(w)
        if fix and on:
            if missing_inputs[int(lock)]:raise ValueError(('incomplete active overlay',ds[t],missing_inputs[int(lock)]))
            for k in risk[int(lock)]:
                if not closed(k,t,split) and not np.isfinite(A[t,k]):raise ValueError(('missing active price',ds[t],names[k]))
        target={k:v for k,v in risk[int(lock)].items() if (not fix or not closed(k,t,split)) and (k in prev or rsi(t,k)<=70)} if on else {}
        oldpause=pause
        if not on:pause=0;peak=None
        elif name=='SF':
            peak=max(peak or nav[-1],nav[-1]);dd=1-nav[-1]/peak
            cand=[k for k in cur[:6] if not fix or not closed(k,t,split)]
            h=A[t-99:t+1,cand];h=h[:,np.isfinite(h).all(0)]
            above=h.shape[1]>=3 and (h[-1]/h[0]).mean()>=(h/h[0]).mean()
            if pause:
                if pause==1 and dd>=.15:pause=2
                elif above:pause=0;peak=nav[-1]
            elif hold:
                if dd>=.15:pause=2
                elif dd>=.10:pause=1
        if pause==1:target={k:v*.5 for k,v in target.items()}
        if pause==2:target={}
        drift=name!='base' and close and any(hold.get(k,0)/nav[-1]>v+.05 for k,v in target.items())
        previous_targets={k:v for k,v in prev.items() if not (case=='park' and closed(k,t,True))}
        full=annual or previous_targets!=target or drift or pause!=oldpause
        prev=target.copy()
        b=t+1;cash*=1+C[t]*(D[b]-D[t]).days/36000;gold*=G[b]/G[t]
        for k in list(hold):
            n=names[k]
            if np.isfinite(A[b,k]) and not(split and closed(k,b)):
                hold[k]*=A[b,k]/A[t,k];continue
            old=hold.pop(k)
            if not closed(k,b,split):raise ValueError(('unexpected missing held quote',ds[b],n))
            ref=prices[(n,ds[t])]
            assert ref>0
            num=old/ref
            if (not account and not(split and n=='S-202004')):
                amount=old*(31.01666668/30.95 if n=='WBD' else 1)
                cash+=amount;notes.append([ds[b],n,'old_proxy',old/nav[-1],ref,amount/num,ds[b]]);continue
            e=events[n];recipient=e['security'];ratio=float(e['ratio']);usd=float(e['cash_usd'])
            if n=='EP-201205':usd+=epw*.640
            if n=='S-202004':recipient='S-202004'
            if recipient not in ('','KMI','S-202004','ACT','FCX','new MRK'):raise ValueError(('needs recipient quotes',n))
            # Separate cash and securities. No receipt-day inference from price gaps.
            # The EP warrant is an explicitly frozen fair value proxy until monetization.
            wait=lag if case!='timing' or n=='WBD' else 2
            due=max(b+wait,D.get_loc('2013-07-12') if n=='S-202004' else b)
            if case=='hold' and n=='S-202004':
                # Sensitivity only: keep the small successor position to year-end, never buy new S.
                due=D.get_loc('2013-12-31')
                pending.append((b+lag,num*usd,'',0.,n));usd=0.
            pending.append((due,num*usd,recipient,num*ratio,n))
            notes.append([ds[b],n,'receivable',old/nav[-1],ref,(usd+ratio*successor_quote(recipient,ds[b]) if recipient and recipient!='S-202004' else float(e['cash_usd'])+ratio*6.28 if recipient else usd),ds[due]])
        unpaid=0.;retained=[]
        for entry in pending:
            due,amount,s,u,n=entry
            # SEC EX-99.1 0001193125-13-465897: first post-completion mark.
            # No execution on the July 11 when-issued market.
            if s=='S-202004' and ds[b]=='2013-07-11':
                gross=amount+6.28*u
            elif s=='S-202004':gross=amount+u*A[b,ix[s]]*prices[(s,'2013-07-12')]/A[D.get_loc('2013-07-12'),ix[s]]
            else:gross=amount+(u*successor_quote(s,ds[b]) if u else 0)
            if b>=due:
                # A separate, hypothetical sale, including fee on stock and warrant legs.
                if not np.isfinite(gross) or gross<=0:raise ValueError(('invalid entitlement',ds[b],n))
                cash+=gross-fee*(gross-amount+(.64*epw*u/.4187 if n=='EP-201205' else 0))
                notes.append([ds[b],n,'scenario_receipt',gross/nav[-1],None,None,ds[b]])
            else:
                unpaid+=gross;retained.append(entry)
        pending=retained
        value=cash+gold+sum(hold.values())+unpaid
        if full or close:
            orig=target.copy()
            target={k:v for k,v in target.items() if np.isfinite(A[b,k]) and (not fix or not closed(k,b,split))}
            for k in orig.keys()-target.keys():notes.append([ds[b],names[k],'rejected_leg' if full else 'stale_target',orig[k],None,None,ds[t]])
            net=value
            for _ in range(12):
                available=net-unpaid
                eq={k:available*v for k,v in target.items()} if full else hold
                metal=0 if pause else max(0.,available-sum(eq.values()))*(.8 if Y[t-2]<Y[t-65] else .5)
                net=value-fee*(abs(metal-gold)+sum(abs(hold.get(k,0)-eq.get(k,0)) for k in hold.keys()|eq.keys()))
            hold=eq;gold=metal;cash=net-unpaid-gold-sum(hold.values());value=net
            assert cash>=-1e-8 and all(np.isfinite(A[b,k]) and A[b,k]>0 for k in hold)
            signals.append([ds[t],ds[b],int(on),int(lock),pause,int(full),sum(orig.values()),sum(target.values()),','.join(names[k] for k in target)])
        assert np.isfinite(value) and value>0
        nav.append(value);positions.append([ds[b],value,cash/value,gold/value,unpaid/value,sum(hold.values())/value,','.join(names[k] for k in hold)])
    return (pd.Series(nav,index=D[start:]),notes,signals,positions,basket_check)
if __name__=='__main__':
    summary=[];allnotes=[];daily={};yy={}
    for m in ['base','NVRED','SF']:
        for case,lag,warrant in [('old',2,1.91),('block',2,1.91),('economic',2,1.91),('identity',2,1.91),('scenario',2,1.91),('scenario',1,1.91),('scenario',5,1.91),('scenario',2,0.),('park',2,1.91),('hold',2,1.91),('timing',3,1.91)]:
            v,n,s,p,ck=replay(m,case,lag,epw=warrant)
            label=m+'_'+case+'_'+str(lag)+'_'+str(warrant)
            summary.append([m,case,lag,warrant,*metrics(v)])
            allnotes.extend([[label]+row for row in n])
            daily[label]=v;yy[label]=v.groupby(v.index.year).last().pct_change(fill_method=None)
            if case in ('old','scenario') and lag==2 and warrant==1.91:
                pd.DataFrame(s,columns='signal execution on lock pause full requested remaining tickers'.split()).to_csv(O/(m+'_'+case+'_signals.csv'),index=False)
                pd.DataFrame(p,columns='date nav cash gold receivable stocks securities'.split()).to_csv(O/(m+'_'+case+'_positions.csv'),index=False)
                if case=='old' and m=='base':
                    pd.DataFrame(ck,columns='date mode on lock current members missing legacy_vol'.split()).to_csv(O/'monthly_input.csv',index=False)
    out=pd.DataFrame(summary,columns='model case lag warrant cagr_pct maxdd_pct ytd_pct dd26_pct'.split())
    out.to_csv(O/'metrics.csv',index=False);print(out.to_string(index=False))
    pd.DataFrame(allnotes,columns='label date ticker action weight prior_close value_per_old_share reference_date'.split()).to_csv(O/'actions.csv',index=False)
    pd.DataFrame(daily).to_csv(O/'daily.csv',index_label='date');pd.DataFrame(yy).to_csv(O/'annual.csv',index_label='year')
