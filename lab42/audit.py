import pandas as pd,numpy as np,json
from pathlib import Path
from test_family import sign,holm
O=Path('lab42/results')
def save(x,name):x.to_csv(O/(name+'.csv'),float_format='%.10g')
n=pd.read_csv(O/'nav.csv.gz',index_col=0,parse_dates=True)
assert n.index.is_unique and n.index.is_monotonic_increasing and len(n)==4025
r=n.pct_change().iloc[1:];logs=np.log1p(r).groupby(r.index.year).sum()
assert len(logs)==16
save(logs,'annual_log')
def case(x,s):
    return x.filter(regex='__'+s+'$').rename(columns=lambda a:a.split('__')[0])
m=[]
for lo,hi in [(2010,2025),(2010,2017),(2018,2025),(2010,2019),(2020,2022),(2023,2025),(2010,2023)]:
    a=r.loc[str(lo):str(hi)];v=(1+a).cumprod()
    y=pd.DataFrame(dict(cagr=v.iloc[-1]**(252/len(v))-1,mdd=(v/v.cummax().clip(lower=1)-1).min(),vol=a.std()*np.sqrt(252),sharpe0=a.mean()/a.std()*np.sqrt(252),worst_day=a.min(),start=lo,end=hi))
    m.append(y)
save(pd.concat(m),'metrics')
primary=[('fusionV','mom'),('fusionL','mom'),('delay','mom'),('mom_volume','mom'),('SPY_hyst','SPY_ma'),('SPY_panic','SPY_hyst'),('mom_panic_both','mom_panic_dynamic'),('balanced','balanced_plain')]
diag=[(k+str(j),'mom'+str(j)) for j in (10,14) for k in ('fusionV','fusionL')]
diag+=[(k,'mom') for k in ('ind_confirm','ind_lowmax','ind_res','dual','res','lowmax','confirm','mom_panic','mom_fixed')]
diag+=[('fusionV','ind_confirm'),('fusionL','ind_lowmax'),('mom','old_raw'),('old_dual_res','old_raw'),('old_dr_skipmonth','old_dual_res'),('29_quality','29_raw_matched'),('31_low_growth','31_raw_matched'),('old_margin_broad','old_margin_mom_broad'),('old_profit_broad','old_profit_mom_broad'),('balanced_gold','balanced'),('balanced','old_R35'),('balanced','SPY'),('balanced','6040')]
for b in ['mom','SPY']:
    diag.extend([(b+'_'+k,b+'_const_'+k) for k in ['ma','breadth','hyst','panic']+(['volume'] if b=='mom' else [])])
    diag.extend([(b+'_panic_'+k,b+'_panic') for k in ['dynamic','fixed','both','bond']])
    diag.extend([(b+'_panic_both',b+'_panic_fixed'),(b+'_panic_dynamic',b+'_panic_bond')])
diag.append(('mom_volume','mom_monthly'))
for b in ('SPY','mom'):
    diag.extend([(b+'_panic_'+k,b+'_panic_corecash') for k in ['fixed','both']])
    diag.append((b+'_fixed',b+'_fixedcash'))
rows=[];spreads={}
c=case(logs,'primary');daily=case(r,'primary')
for a,b in primary+diag:
    v=c[a]-c[b];t=case(logs,'cost30');z=case(logs,'zero')
    spreads[a+'-'+b]=v
    # scale both series down to the smaller realized volatility using a common cash proxy
    rf=pd.read_csv(O/'TB3MS.csv',parse_dates=['date']).set_index('date').TB3MS
    rf.index=rf.index.to_period('M')
    y=rf.reindex(n.index[:-1].to_period('M')-2).values/100
    cash=np.expm1(np.log1p(np.maximum(0,y*365/360/(1-y*91/360)-.002))*np.diff(n.index.values).astype('timedelta64[D]').astype(int)/365)
    def scale(k):
        ex=daily[k].values-cash
        beta=min(np.std(daily[a].values-cash),np.std(daily[b].values-cash))/np.std(ex)
        return np.log1p(cash+ex*beta).sum()/16
    rows.append(dict(arm=a,base=b,mean=v.mean(),wins=(v>1e-12).sum(),early=v.iloc[:8].mean(),late=v.iloc[8:].mean(),drop2=v.nsmallest(14).mean(),loo_min=(v.sum()-v.max())/15,worst=v.min(),best=v.max(),best_year=v.idxmax(),rolling5_min=v.rolling(5).mean().min(),rolling5_positive=(v.rolling(5).mean()>1e-12).sum(),cost30=(t[a]-t[b]).mean(),zero=(z[a]-z[b]).mean(),equal_excess_vol=scale(a)-scale(b),p=sign(v.values) if (a,b) in primary else None))
pairs=pd.DataFrame(rows)
pairs.loc[:7,'holm']=holm(pairs.iloc[:8].p)
pairs['pass_family']=(pairs.holm<=.05)&(pairs[['mean','early','late','drop2','cost30','zero']]>0).all(axis=1)
save(pairs,'pairs')
print(pairs.iloc[:8][['arm','base','mean','drop2','cost30','zero','p','holm']])
delta=pd.DataFrame(spreads)
for k,z in json.load(open('lab33/regional.json'))['aggregate'].items():
    delta['regional_'+k]=[z['annual'][str(j)]['fav']-z['annual'][str(j)]['mid'] for j in delta.index]
save(delta,'attribution');save(delta.corr(),'edge_corr');save(daily.corr(),'daily_corr')
save(delta.rolling(5).mean().dropna(),'rolling5')
ic=pd.read_csv(O/'ic.csv')
save(ic.groupby(['signal','horizon']).agg(meanIC=('ic','mean'),meanProjected=('partial','mean'),n=('ic','size'),excluded=('missing','sum'),observed=('n','sum')),'decay')
save(pd.read_csv(O/'overlap.csv').groupby('signal').mean(numeric_only=True),'factor_corr')
a=pd.read_csv('lab28/common.csv',index_col=0)
a['stock60_bond40']=.6*a.sp500_tr+.4*a.ust10_model
a['gold10_replace_equity']=.5*a.sp500_tr+.4*a.ust10_model+.1*a.gold_price
a['cash10_replace_equity']=.5*a.sp500_tr+.4*a.ust10_model+.1*a.bill3m_proxy
save(a,'long_panel')
eras=[]
for l,h in [(1970,2024),(1970,1979),(1980,1999),(2000,2009),(2010,2024),(1970,2022)]:
    x=a.loc[l:h];y=(1+x).cumprod()
    eras.append(pd.DataFrame(dict(start=l,end=h,cagr=y.iloc[-1]**(1/len(x))-1,annual_end_mdd=(y/y.cummax().clip(lower=1)-1).min(),vol=x.std())))
save(pd.concat(eras),'eras')
print('PASS',n.shape,'admitted',pairs.pass_family.sum())
links=pd.read_csv(O/'identity_gaps.csv')
links['linked']=links.prior & links.unique
save(links.groupby('arm').agg(slots=('ticker','size'),linked=('linked','sum'),gap=('first_missing','count'),terms=('known_cash','sum')),'link_summary')
