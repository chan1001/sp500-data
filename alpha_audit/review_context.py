"""Scale a sleeve inside two illustrative portfolios. Test a pre-ETF proxy separately."""
from review_ledger import *
def mix(w):
    portfolios={k:sim(k) for k in names}
    rows=[]
    for label,r in [('cash',cash.loc[d]),('SPY',x.SPY.pct_change(fill_method=None).loc[d])]:
        for k,a in portfolios.items():
            # Rebalance the sleeve to w only at the start of each calendar year.
            u=np.exp(a.log.groupby(d.year).cumsum())
            v=np.exp(np.log1p(r).groupby(d.year).cumsum())
            nav=w*u+(1-w)*v
            ret=np.log(nav/nav.groupby(d.year).shift().fillna(1))
            weight=w*u/nav
            gold=weight*a.gold
            rows.append([label,w,k,cagr(ret),dd(ret)[0],weight.max(),gold.max(),gold.idxmax().date()])
    return pd.DataFrame(rows,columns=['rest','share','key','cagr','mdd','peak_sleeve','peak_gold','date'])
def early():
    # Mechanism only. Not an ETF backtest. Mark the first session each month,
    # compare that month's average USD gold to the following month's average.
    # Three-month cash proxy throughout for dates before DGS1MO began.
    v=q("select date,adj_close from 'ref.parquet' where ticker='SPY' and date<='2025-12-31' order by date").df().set_index('date').adj_close
    state=dict(market_on=False,under_97_streak=0,lock_top6=False)
    avg=pd.read_excel('gold.xlsx',sheet_name='Monthly Prices',header=None)
    assert str(avg.iloc[4,69]).lower().strip()=='gold',avg.iloc[:6,69]
    m=avg.iloc[6:,[0,69]].dropna()
    m.index=pd.PeriodIndex(m[0].str.replace('M','-'),freq='M')
    price=m[69].astype(float)
    r=price.shift(-1)/price-1
    short=read('DGS3MO').reindex(v.index,method='ffill').shift(3)
    nom=source['N'].reindex(v.index,method='ffill').shift(3)
    N=nom<nom.shift(63)
    points=[]
    for j in range(200,len(v)):
        month=v.index[j].month!=v.index[j-1].month
        p=v.iloc[j-200:j].tolist()
        state=market_step(state,p[-1],statistics.mean(p),statistics.mean(p[-50:]),bool(month))
        mth=v.index[j].to_period('M')
        if month and pd.Period('1996-01')<=mth and mth in r and np.isfinite(r[mth]):
            points.append([mth,mth.year<2006,not state['market_on'],bool(N.iloc[j]),r[mth]-short.iloc[j]/1200])
    df=pd.DataFrame(points,columns=['month','pre','off','N','excess'])
    df=df[df.month!=pd.Period('2005-12')]
    print('Earliest, latest',df.month.min(),df.month.max())
    print(df.groupby(['pre','off','N']).excess.agg(['size','mean','median']).round(5))
    print(df.groupby(['pre','N']).excess.agg(['size','mean','median']).round(5))
if __name__=='__main__':
    for w in map(float,sys.argv[1:]):
        print(mix(w).round(6).to_string(index=False))
    early()
