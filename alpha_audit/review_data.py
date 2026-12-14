"""Independent reassembly of the inputs. No trading or production updates."""
from pathlib import Path
import sys, json, statistics
import numpy as np, pandas as pd, duckdb
sys.path.insert(0,'live2027')
from data_gate import archived_rsi14_last
from signal_engine import market_step
from admission import evaluate
q=duckdb.connect().execute
last='2026-12-11'
hist=[(pd.Timestamp(d),pd.Timestamp(e),dict(w)) for d,e,w in json.load(open('targets'))['rows'] if '2006'<=e<'2026']
stocks=sorted({s for _,_,m in hist for s in m})
allprices=q(f"""select date,ticker,adj_close from 'ref.parquet'
    where date between '2003-01-01' and '{last}' and ticker in {tuple(stocks+['GLD','SPY'])}""").df()
x=allprices.pivot(index='date',columns='ticker',values='adj_close').dropna(subset=['SPY'])
t=x.index
days=t[t.year>=2006]; d=days[days.year<=2025]
ix=t.get_indexer(d)
assert [(t[j-1],t[j]) for j in ix]==[(a,b) for a,b,m in hist]
# Verified, prior-day RSI only, with the same 500-bar limit as gated.py.
admitted=frozenset(); holdings=[]
xa=x[stocks].to_numpy()
for h,(_,_,basket) in zip(ix,hist):
    rsi={s:archived_rsi14_last(xa[max(0,h-500):h,stocks.index(s)].tolist()) for s in basket if s not in admitted}
    entry=evaluate(admitted,basket,rsi,missing_policy='live_candidate')
    admitted=entry.admitted
    holdings.append([entry.target.get(s,0.) for s in stocks])
W=np.array(holdings)
empty=W.sum(axis=1)<1e-10
month=t.month.to_numpy()
monthly=(month[1:]!=month[:-1])
resets=np.r_[True,np.any(np.abs(W[1:]-W[:-1])>1e-11,axis=1)|(np.diff(d.year)!=0)]
reviews=resets|monthly[ix-1]
series=x.SPY.tolist()
state=dict(market_on=False,under_97_streak=0,lock_top6=False)
off=pd.Series(False,index=t)
for j in range(199,len(t)-1):
    v=series[j-199:j+1]
    state=market_step(state,v[-1],statistics.mean(v),statistics.mean(v[-50:]),bool(monthly[j]))
    off.iloc[j+1]=not state['market_on']
def read(s):
    u=pd.read_csv(s+'.csv',index_col=0,parse_dates=True).iloc[:,0].dropna()
    assert u.index.is_unique and u.index.is_monotonic_increasing
    return u
source={'N':read('DGS10'),'bill':read('rates'),'policy':pd.concat([read('DFEDTAR'),read('DFEDTARU')])}
def signs(n=63,lag=3,data=source):
    # search original observation dates, not shifted provider timestamps
    pos=t.get_indexer(days)-lag
    signal={}
    for name,z in data.items():
        i=z.index.searchsorted(t[pos],side='right')-1
        j=z.index.searchsorted(t[pos-n],side='right')-1
        assert (j>=0).all() and (z.index[i]<=t[pos]).all() and (z.index[j]<=t[pos-n]).all()
        signal[name]=(z.to_numpy()[i]<z.to_numpy()[j])
    return pd.DataFrame({'N':signal['N'],'C':signal['bill']&signal['policy']},index=days)
flag=signs()
rate=source['bill'].reindex(t,method='ffill')
cash=(rate.shift(2)*t.to_series().diff().dt.days/36500).loc[days]
ret=x[stocks].pct_change(fill_method=None).loc[d]
missing=ret.isna().to_numpy()&np.vstack([np.zeros(len(stocks),bool),W[:-1]>0])
stock_r=ret.T.fillna(cash).T.to_numpy()
def get_fund(k):
    a=pd.read_excel(k+'-archive.xlsx',sheet_name=1,usecols=[0,1])
    s=pd.Series(pd.to_numeric(a.iloc[:,1],errors='coerce').values,index=pd.to_datetime(a.Date,format='%d-%b-%Y')).dropna().sort_index()
    assert s.index.is_unique
    if k=='gldm':s.loc[:'2022-02-22']*=2
    return s.reindex(t)
funds={k:get_fund(k) for k in ['gld','gldm']}
old=x.GLD.pct_change(fill_method=None).loc[d]
unpriced=funds['gld'].loc[days].isna()
assert list(days[unpriced])==[pd.Timestamp('2007-11-12')]
gld=funds['gld'].fillna(x.GLD).pct_change(fill_method=None).loc[days]
mini=funds['gldm'].pct_change(fill_method=None).loc[days]
assert gld.notna().all() and mini.loc['2019':].notna().all()
def audit():
    print('sessions, full resets, reviews, stock-free',len(d),sum(resets),sum(reviews),sum(empty))
    print('market OFF count / disagreements with stock-free:',off.loc[d].sum(),sum(off.loc[d]!=empty))
    print('active delayed marks',[ (s,sum(missing[:,i])) for i,s in enumerate(stocks) if missing[:,i].any()])
    for s,u in [('GLD',x.GLD.loc[d]),('GLDM',None)]:
        k=s.lower()
        z=q(f"select datetime, close from 'kline_1d_us_*.parquet' where coin='{s}' order by datetime").df().set_index('datetime').close
        if k=='gldm':z.loc[:'2022-02-22']*=2
        for label,p in [('original',u),('AlphaPilot',z)]:
            if p is None:continue
            y=funds[k].loc[p.index]
            dif=(p-y).abs()
            delta=(p.pct_change(fill_method=None)-y.pct_change(fill_method=None)).abs()*1e4
            print(s,label,'n,missing, >0.005,maximum abs diff, >1bp daily, maximum bp, date',len(y),sum(y.isna()),sum(dif>.005),dif.max(),sum(delta>1),delta.max(),delta.idxmax())
            print('dates with >10 bp differences',delta[delta>10].index.strftime('%Y-%m-%d').tolist()[:15])
    ap=q("select datetime,year10,month1 from 'treasury_1d_us_*.parquet' order by datetime").df().set_index('datetime')
    sel=d[reviews&(d.year>=2017)]
    for adj in [0,1]:
        z=source.copy()
        for field,k in [('year10','N'),('month1','bill')]:
            y=ap[field].dropna().copy();y.index-=pd.Timedelta(days=adj)
            print('AP calendar offset',adj,k,len(y),sum(np.isclose(y,source[k].reindex(y.index))))
            z[k]=pd.concat([source[k].loc[:'2015'],y]).sort_index()
        print('AP different decisions, n=',len(sel),(signs(data=z).loc[sel]!=flag.loc[sel]).sum().to_dict())
    a=pd.concat([pd.read_csv(p).rename(columns=str.lower) for p in Path('.').glob('yield-*.csv')])
    a.index=pd.to_datetime(a.date,format='%m/%d/%Y')
    a=a.sort_index().loc['2005':last]
    assert a.index.is_unique
    z=source.copy()
    for key,col in [('N','10 yr'),('bill','1 mo')]:
        y=a[col].dropna()
        u=source[key].loc['2005':last]
        print('Treasury vs FRED',key,len(y),len(u),sum(np.isclose(y,u.reindex(y.index))))
        z[key]=y
    print('UST signal diff', (signs(data=z).loc[d[reviews]]!=flag.loc[d[reviews]]).sum().to_dict())
    print('signal cross on reviews')
    print(pd.crosstab(flag.loc[d[reviews]].N,flag.loc[d[reviews]].C))
    print('on market-off reviews')
    print(pd.crosstab(flag.loc[d[reviews&empty]].N,flag.loc[d[reviews&empty]].C))
    print('2026 through',days[-1],sum(off.loc['2026':]))
if __name__=='__main__':audit()
