"""Analyze defense in isolation without stocks, without any issuer quotes in output."""
from review_ledger import *
active=['H','N80','CN80','N']
E=np.flatnonzero(reviews&empty)
starts,ends=spans(empty).T
assert len(starts)==14 and len(E)==54
stop=np.where(reviews)[0][np.searchsorted(np.where(reviews)[0],E)+1]
assert np.array_equal(np.unique(np.concatenate([np.arange(i,j) for i,j in zip(E,stop)])),np.flatnonzero(empty))
zs=np.log1p(gld.loc[d].values)
cs=np.log1p(cash.loc[d].values)
def book(alpha):
    """Reserve only: one-way fee paid on gold, liquidated to cash at exit.
    Vectorized over scenarios. No fee on cash or stocks."""
    g,c=0.,1.
    returns=[];weights=[]
    for j,(s,e) in enumerate(zip(E,stop)):
        if s in starts:g,c=0.,1.
        before=g+c
        amt=alpha[...,j]
        net=before
        for _ in range(6):net=before-.001*np.abs(net*amt-g)
        g,c=net*amt,net*(1-amt)
        growth=np.exp(zs[s+1:e+1].cumsum())
        interest=np.exp(cs[s+1:e+1].cumsum())
        wa=amt[...,None]*np.r_[1,growth[:-1]]
        wc=(1-amt[...,None])*np.r_[1,interest[:-1]]
        weights.append((wa/(wa+wc)).sum(axis=-1))
        g,c=g*growth[-1],c*interest[-1]
        if e in ends:
            c=c+.999*g
            g=0.
        returns.append(np.log((g+c)/before))
    return np.stack(returns,axis=-1),np.stack(weights,axis=-1).sum(axis=-1)/empty.sum()
def aligned(p):
    y,w=book(p)
    lo=0.*w;hi=lo+1.
    for _ in range(18):
        a=(lo+hi)/2
        r,v=book(a[...,None]*np.ones(len(E)))
        lo=np.where(v<w,a,lo)
        hi=np.where(v>=w,a,hi)
    assert np.max(abs(v-w))<.00001
    return y,r,a,w
if __name__=='__main__':
    rows=[]
    # Rotate only within the sequence of market-off review dates, avoiding differences in stock exposure.
    for k in active:
        v=target[k][E]
        rotations=np.stack([np.roll(v,i) for i in range(len(E))])
        y,r,a,w=aligned(rotations)
        if k=="H":r=y.copy();a[:]=.5
        edge=y-r
        cycles=np.array([edge[0][(E>=s)&(E<e)].sum() for s,e in zip(starts,ends)])
        print(k,'all off avg, control, net log extra per 20 full years, shifts >=, cycles pos, cycles neg, best, without best, no 08/20/25')
        exclude=np.isin(d[E].year,[2008,2020,2025])
        print(w[0],a[0],edge[0].sum()/20,np.sum(edge[1:].sum(axis=1)>=edge[0].sum()-1e-9),sum(cycles>1e-8),sum(cycles< -1e-8),
                d[starts[cycles.argmax()]] if k!="H" else "no edge",(cycles.sum()-cycles.max())/20,edge[0][~exclude].sum()/17)
        print('off time value across episodes',cycles.round(5))
        for s,e,b in zip(starts,ends,cycles):
            ids=np.where((E>=s)&(E<e))[0]
            t,u=y[0,ids].sum(),r[0,ids].sum()
            rows.append(dict(key=k,entry=d[s].date(),exit=d[e].date(),days=e-s,weight=w[0],fixed=a[0],
              ret=np.expm1(t),fixedret=np.expm1(u),extralog=b))
    df=pd.DataFrame(rows)
    df.to_csv('review_defense.csv',index=False)
    v=df.pivot(index='entry',columns='key',values='ret')
    print('NET reserve only results incl. gold buy and sale, no equity turnover',v.round(5))
    for k in active[1:]:
        print(k,'vs H',sum(v[k]>v.H+1e-8),sum(v[k]<v.H-1e-8))
    # AP and issuer close prices, and AP US equity return robustness.
    a=q("""with rows as (select datetime::date dt,coin,close from 'kline_1d_us_*.parquet'
        where coin in """+str(tuple(stocks+['SPY','GLDM','GLD']))+"""), pr as (select *,lag(close) over w as prev,
        lag(dt) over w as prevday from rows window w as (partition by coin order by dt))
        select dt,coin,prevday,(close+coalesce(div,0))*coalesce(split,1)/prev-1 as ret from pr
        left join (select date dt,symbol coin,sum(dividend) div from 'dividends_us.parquet' group by all) using(dt,coin)
        left join (select date dt,symbol coin,product(numerator/denominator) split from 'splits_us.parquet' group by all) using(dt,coin)""").df()
    a=a.loc[(a.dt>='2016-01-05')&(a.dt<='2025-12-31')].copy()
    valid=d.get_indexer(a.prevday)+1==d.get_indexer(a.dt)
    b=a[valid].pivot(index='dt',columns='coin',values='ret').reindex(d)
    ar=b.reindex(columns=stocks).to_numpy()
    valid=np.isfinite(ar)
    use=(d.year>=2017)[:,None]&np.vstack([np.zeros(len(stocks),bool),W[:-1]>0])
    print('stock marks 2017+, available, unmatched, >10bp',sum(use.sum(axis=1)),(valid&use).sum(),(~valid&use).sum(),((abs(ar-stock_r)>.001)&use).sum())
    print('unmatched stocks',[s for s,m in zip(stocks,(~valid&use).sum(axis=0)) if m])
    returns=np.where(valid,ar,stock_r)
    for etf,first,main in [('GLD',2017,gld),('GLDM',2019,mini)]:
        assert b.loc[str(first):,etf].notna().all()
        print(etf,first,'baseline vs AP gold vs AP gold and stock marks')
        for k in names:
            z=[sim(k,price=pp,sg=ss,start=first) for pp,ss in [(main,stock_r),(b[etf],stock_r),(b[etf],returns)]]
            print(k,[(round(cagr(u.log),6),round(measures(u)['offdd'],5)) for u in z])
    # Independent SPY reassembly using AP adjusted returns; reset seed from 2016.
    px=(1+b.SPY.loc['2016-01-05':]).cumprod()
    assert px.notna().all()
    s=dict(market_on=False,under_97_streak=0,lock_top6=False)
    mismatch=[]
    arr=px.tolist()
    for j in range(199,len(px)-1):
        v=arr[j-199:j+1]
        s=market_step(s,v[-1],statistics.mean(v),statistics.mean(v[-50:]),bool(px.index[j].month!=px.index[j+1].month))
        if px.index[j+1].year>=2017 and s['market_on']==off.loc[px.index[j+1]]:mismatch.append(px.index[j+1])
    print('AP SPY signal mismatches 2017–25',len(mismatch),mismatch[:10])
