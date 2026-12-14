"""Diagnostic comparisons at fixed signal definitions. Run after review_ledger.py."""
from review_ledger import *
pop=names[2:]
P={k:sim(k) for k in names}
L=pd.DataFrame({k:v.log for k,v in P.items()})
Y=annual(L)
def bootstrap(a,b):
    x,y=np.asarray(a),np.asarray(b)
    n=len(x)
    v=np.random.default_rng(35070).integers(0,n,(20000,n//2))
    j=np.concatenate([v,(v+1)%n],axis=1)
    boot=np.exp(x[j].mean(axis=1))-np.exp(y[j].mean(axis=1))
    return np.quantile(boot,[.025,.975])
def mean_rate(a):
    return np.expm1(a.mean())
def diff(k,reference,z,**extra):
    a,b=Y[k].align(z,join='inner')
    delta=a-b
    def gap(u):
        return mean_rate(a.loc[u])-mean_rate(b.loc[u]) if np.any(u) else np.nan
    low,high=bootstrap(a,b)
    return dict(key=k,reference=reference,years=len(a),ann=mean_rate(a),control_ann=mean_rate(b),
      gap=gap(a.index>0),early=gap(a.index<2016),late=gap(a.index>=2016),
      no_best=gap(a.index!=delta.idxmax()),no_crises=gap(~a.index.isin([2008,2020,2025])),
      no_gaps=gap(~a.index.isin([2009,2012,2015])),through23=gap(a.index<=2023),
      low=low,high=high,wins=(delta>1e-8).sum(),losses=(delta< -1e-8).sum(),**extra)
def match(k):
    # Freeze the original cap, if any. Identify constant shares achieving the
    # realized overall and within-state mean weights. Not tradable benchmarks.
    true=P[k]
    goals=[true.gold.mean(),true.gold[empty].mean(),true.gold[~empty].mean()]
    lo=np.zeros(3);hi=np.ones(3)
    for _ in range(18):
        z=(lo+hi)/2
        a=sim(k,custom=np.full(len(d),z[0]))
        b=sim(k,custom=np.where(empty,z[1],z[2]))
        now=np.array([a.gold.mean(),b.gold[empty].mean(),b.gold[~empty].mean()])
        lo=np.where(now<goals,z,lo)
        hi=np.where(now>=goals,z,hi)
    assert abs(now-goals).max()<1e-5
    return a,b,z
def walk(k):
    # Annual fixed share estimated using only preceding years. Fit by actual
    # dollar exposure ratio in history, not by backtest performance. No cap
    # on the comparison series, so this includes the benefit of the cap itself.
    a=sim('N',custom=np.ones(len(d)))
    u=np.full(len(d),.5)
    for year in range(2016,2026):
        past=d.year<year
        u[d.year==year]=P[k].gold[past].sum()/a.gold[past].sum()
    return sim('H',custom=u)
def attribute():
    out=[]
    for k in pop:
        base=P['H']
        out.append(diff(k,'H',Y.H))
        a,b,shares=match(k)
        for label,control in [('constant',a),('by_stock_state',b),('prior_mean',walk(k))]:
            sub=control.loc['2016':] if label=='prior_mean' else control
            out.append(diff(k,label,annual(sub.log),control_dd=dd(sub.log)[0],
              mean_wt=P[k].gold.loc[sub.index].mean(),control_wt=sub.gold.mean(),
              fixed=shares[0] if label=='constant' else np.nan,
              stock_free=shares[1] if label=='by_stock_state' else np.nan,
              with_stock=shares[2] if label=='by_stock_state' else np.nan))
    out.append(diff('N80','CN80',Y.CN80))
    df=pd.DataFrame(out)
    df.to_csv('review_controls.csv',index=False)
    print(df.drop(columns=['fixed','stock_free','with_stock','years']).round(5).to_string(index=False))
    print('yearly return')
    print(np.expm1(Y).round(4))
def episode():
    rows=[]
    for i,j in spans(empty):
        start,end=d[i],d[j]
        spy=x.SPY.loc[start:end]
        a=L.iloc[i+1:j+1]
        for k in names:
            z=a[k]
            worst,u,v=dd(z)
            rows.append(dict(key=k,begin=start.date(),exit=end.date(),days=j-i,spy=spy.iloc[-1]/spy.iloc[0]-1,
               ret=np.expm1(z.sum()),dd=worst,high=d[i+u].date(),low=d[i+v].date(),mean=P[k].gold.iloc[i:j].mean(),
               gap=np.expm1(z.sum())-np.expm1(a.H.sum()),loggap=z.sum()-a.H.sum()))
    df=pd.DataFrame(rows)
    df.to_csv('review_episodes.csv',index=False)
    print('holding returns and drawdowns')
    print(df.pivot(index='begin',columns='key',values=['ret','dd']).round(4).to_string())
    print('vs H, winning / losing off episodes and net attribution')
    for k in pop:
        b=df[df.key==k]
        print(k,(b.gap>1e-6).sum(),(b.gap< -1e-6).sum(),b.loggap.sum()/(Y[k]-Y.H).sum(),b.gap.min(),b.gap.max())
    # market below its prior high by 20% on preceding close; a subset may hold stock
    underwater=(x.SPY/x.SPY.cummax()-1).shift(1).loc[d]<=-.2
    print('market down >=20% from running high',sum(underwater),sum(underwater&np.r_[False,empty[:-1]]))
    print('mean gold exposure on prior day',[(k,round(P[k].gold.shift()[underwater].mean(),4)) for k in names])
    # Jointly down, especially relevant to aggressive gold defensive stances.
    stock_free=np.r_[False,empty[:-1]]
    down=(x.SPY.pct_change(fill_method=None).loc[d]<-.02)&(gld.loc[d]<-.01)&stock_free
    print('stock-free, SPY <-2% and GLD <-1%',sum(down),np.expm1(L[down]).agg(['mean','min']))
    # From flat entry through first review to exit, excluding stock turnover and prior equity losses.
    print('2026 actual rule checks using stock-free intervals only')
    new=off.loc['2026':]
    for i,j in spans(new.to_numpy()):
        z=new.index[i:j+1]
        print(z[0],z[-1],len(z),flag.loc[z[0]].to_dict())
        growth=pd.DataFrame(dict(GLD=gld,GLDM=mini,cash=cash)).loc[z[1:]].add(1).cumprod()
        print('gross no fees',growth.iloc[-1]-1,(growth.GLDM+growth.cash).iloc[-1]*.5-1)
    v=mini.loc['2026':];worst,i,j=dd(np.log1p(v));print('2026 GLDM price drawdown',worst,mini.index[-len(v)+i-1],mini.index[-len(v)+j-1])
def signal_cases():
    rows=[]
    ev=np.flatnonzero(reviews)
    for i,j in zip(ev,np.r_[ev[1:],len(d)]):
        # Contribution assigned on [current close, next review), includes current
        # turnover, plus return earned on holdings up to next review pre-trade.
        row=dict(date=str(d[i].date()),days=j-i,off=empty[i],N=flag.N.iloc[i],C=flag.C.iloc[i])
        for k in ['H','Ncap','N80','CN80']:
            a=P[k]
            t1=a.log.iloc[i+1:j+1].sum()
            t1+=np.log1p(-.001*a.tr.iloc[i])
            if j<len(d):t1-=np.log1p(-.001*a.tr.iloc[j])
            row[k]=t1
            row[k+'_weight']=a.gold.iloc[i]
        rows.append(row)
    df=pd.DataFrame(rows)
    for k in ['H','Ncap','N80','CN80']:
        assert abs(df[k].sum()+np.log1p(cash.iloc[0])-Y[k].sum())<1e-10
    df['d_N80_CN80']=df.N80-df.CN80
    df['d_N80_H']=df.N80-df.H
    df['d_Ncap_H']=df.Ncap-df.H
    print('decisions by group')
    print(df.groupby(['off','N','C']).agg({'days':['size','sum'],'d_N80_CN80':'sum','d_N80_H':'sum','d_Ncap_H':'sum'}).round(6))
    print('only C',df[df.C&~df.N][['date','off','days','d_N80_CN80','N80_weight','CN80_weight']].round(5))
    print('max joint weight difference',abs(df.CN80_weight-df.N80_weight).max())
    print('Ncap vs H truly different target dates',sum(abs(df.H_weight-df.Ncap_weight)>1e-7))
    print('gold exposure in full-period max drawdown window',[(k,P[k].gold.loc['2021-02-08':'2021-03-08'].max()) for k in names])
    df.to_csv('review_decisions.csv',index=False)
def stress():
    rows=[]
    for n in [42,63,84]:
        for lag in [3,8]:
            u=rules(signs(n,lag))
            for k in pop:
                a=sim(k,custom=u[k])
                rows.append(dict(case='grid',key=k,n=n,lag=lag,**measures(a)))
    print('grid')
    u=pd.DataFrame(rows)
    print(u.pivot(index=['n','lag'],columns='key',values=['cagr','dd']).round(5))
    # constant log drift shift; keep realized volatility and co-movement in place
    diff=(np.log1p(gld)-np.log1p(cash)).loc[d]
    print('gold minus cash annual log premium',diff.sum()/20)
    for label,ann in [('no_premium',0),('half_premium',diff.sum()/40),('negative3',-.03)]:
        v=np.expm1(np.log1p(gld)-diff.mean()+ann*20/len(d))
        for k in names:
            a=sim(k,price=v)
            rows.append(dict(case=label,key=k,**measures(a)))
    u=pd.DataFrame(rows)
    u.to_csv('review_stress.csv',index=False)
    print(u.query("case!='grid'").pivot(index='case',columns='key',values=['cagr','dd']).round(5).to_string())
if __name__=='__main__':
    episode()
    signal_cases()
    stress()
    attribute()
