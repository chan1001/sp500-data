"""Run from the same directory as review_data.py, independent of exposure.py."""
from review_data import *
names=['F','H','Ncap','N80','CN80','N']
def rules(sig=flag,index=d):
    n,c=sig.loc[index].to_numpy(float).T
    h=np.full_like(n,.5)
    return dict(zip(names,[0*h,h,h+n*.5,h+n*.3,np.minimum(.8,h+.25*n+.25*c),h+n*.5]))
target=rules()
def dd(l):
    a=np.r_[0.,np.cumsum(l)]
    j=np.argmin(a-np.maximum.accumulate(a))
    i=np.argmax(a[:j+1])
    return np.expm1(a[j]-a[i]),i,j
def spans(mask):
    return np.where(np.diff(np.r_[0,mask,0])!=0)[0].reshape(-1,2)
def sim(key,*,custom=None,price=gld,start=2006,fee=10,post=True,delay=0,rf=cash,sg=stock_r):
    """End-of-day active sleeve dollars normalized to NAV after each close.
    Full reviews target post-cost weights. Other reviews never sell stock.
    Optional validation of legacy fee treatment via post=False.
    Delayed reviews keep original information, shift all trades by delay sessions.
    """
    pct=target[key] if custom is None else custom
    limit=(key=='Ncap')
    begin=d.searchsorted(pd.Timestamp(start,1,1))
    gross=1.+np.column_stack([sg,price.loc[d].values,rf.loc[d].values])[begin:]
    assert np.isfinite(gross).all() and gross.min()>0
    out=np.zeros((len(gross),5))
    a=np.zeros(gross.shape[1]);a[-1]=1.
    bps=fee/10000
    for j,r in enumerate(gross):
        i=begin+j-delay
        a*=r
        before=a.sum()
        trade=gtrade=0.
        if i>=begin and reviews[i]:
            after=before
            if resets[i]:
                wish=W[i]
                res=max(0.,1-wish.sum())
                gw=min(res*pct[i],.5 if limit else 1.)
                goal=np.r_[wish,gw,res-gw]
                # total after fees = before minus turnover in stocks and fund
                for it in range(12 if post else 1):
                    trade=abs(after*goal[:-1]-a[:-1]).sum()
                    new=before-bps*trade
                    if abs(after-new)<1e-15:break
                    after=new
                gtrade=abs((after if post else before)*gw-a[-2])
                a=after*goal
            else:
                unused=a[-2]+a[-1]
                for it in range(12 if post else 1):
                    g=min(max(0.,unused-(before-after))*pct[i],(.5 if limit else 1)*after)
                    trade=gtrade=abs(a[-2]-g)
                    new=before-bps*trade
                    if abs(after-new)<1e-15:break
                    after=new
                if post:
                    a[-2:]=g,unused-bps*trade-g
                else:
                    a[-2:]=g,unused-g
                    a*=after/before
            assert abs(a.sum()+trade*bps-before)<1e-10 and a.min()>-1e-10
        nav=a.sum()
        a/=nav
        out[j]=np.log(nav),a[-2],a[-1],trade/before,gtrade/before
    return pd.DataFrame(out,index=d[begin:],columns=['log','gold','cash','tr','gtr'])
def annual(l):
    return l.groupby(l.index.year).sum()
def cagr(l):
    return np.expm1(annual(l).mean())
def measures(a):
    l=a.log
    daily=l.to_numpy()
    v,i,j=dd(daily)
    mark=(a.gold+a.cash>=1-1e-9).values
    worst=min(dd(daily[s+1:e+1])[0] for s,e in spans(mark))
    bymon=np.expm1(l.groupby(l.index.to_period('M')).sum())
    return dict(cagr=cagr(l),dd=v,peakday=str(l.index[max(0,i-1)].date()),lowday=str(l.index[j-1].date()),vol=l.std(ddof=0)*np.sqrt(252),
      mean=a.gold.mean(),maximum=a.gold.max(),offmean=a.gold[mark].mean(),offdd=worst,
      worst_month=bymon.min(),n_gold_trades=(a.gtr>1e-9).sum(),ann_gold_turn=annual(a.gtr).mean(),
      min_cash=a.cash.min(),days_tiny_cash_partial=((a.cash<1e-8)&(a.gold>1e-6)&(~mark)).sum())
def comparison():
    prior=pd.read_csv('exposure.csv').query('start==2006').set_index('key')
    log=[]; paths={}
    for scenario,kw in [('replica',dict(price=old,post=False)),('issuer',dict(post=False)),('main',{}),
                         ('30bp',dict(fee=30)),('delay1',dict(delay=1)),('delay2',dict(delay=2)),
                         ('GLD19',dict(start=2019)),('GLDM19',dict(start=2019,price=mini)),
                         ('GLDM19_delay1',dict(start=2019,price=mini,delay=1))]:
        for key in names:
            a=sim(key,**kw)
            if scenario=='main':paths[key]=a
            m=measures(a)
            if scenario=='replica' and key!='F':
                for field in ('cagr','dd','mean','vol'):
                    assert abs(m[field]-prior.loc[key,field])<1e-11,(key,field,m[field],prior.loc[key,field])
                prev=pd.read_csv('exposure_annual.csv').query('key==@key')
                assert np.allclose(np.expm1(annual(a.log)),prev.ret,rtol=0,atol=1e-11)
            log.append(dict(scenario=scenario,key=key,**m))
    df=pd.DataFrame(log)
    df.to_csv('review_results.csv',index=False)
    print(df.query("scenario=='main'").round(5).to_string(index=False))
    print(df.pivot(index='scenario',columns='key',values='cagr').round(6))
    print(df.pivot(index='scenario',columns='key',values='dd').round(6))
    return paths
if __name__=='__main__':comparison()
