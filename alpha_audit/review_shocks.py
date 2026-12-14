"""Limited counterfactuals for defensive holdings; no stock recommendations."""
from review_ledger import *
def all_defense():
    # Fully defensive throughout each period; no signal imposed on actual equities.
    out=[]
    for k,series in [('GLD',gld),('GLDM',mini)]:
        for year in range(2006 if k=='GLD' else 2019,2027):
            idx=days[days.year==year]
            r=series.loc[idx].values
            c=cash.loc[idx].values
            assert np.isfinite(r).all() and np.isfinite(c).all()
            for name,v in rules(index=idx).items():
                # Initialize portfolio at first trading day's close.
                coin,depo=0.,1.
                logs=[];wg=[]
                for i,dt in enumerate(idx):
                    if i:
                        coin*=1+r[i];depo*=1+c[i]
                    total=coin+depo
                    if i==0 or idx[i-1].month!=dt.month:
                        f=v[i] if name!='Ncap' else .5
                        net=total
                        for _ in range(8):net=total-.001*abs(net*f-coin)
                        coin,depo=f*net,(1-f)*net
                    wg.append(coin/(coin+depo));logs.append(np.log(coin+depo))
                daily=np.diff(np.r_[0,logs])
                out.append(dict(fund=k,year=year,key=name,end=idx[-1].date(),return_dec=np.expm1(logs[-1]),dd=dd(daily)[0],gold_hold=np.prod(1+r[1:])-1,
                                mean=np.mean(wg),max_weight=max(wg)))
    a=pd.DataFrame(out)
    a.to_csv('review_shocks.csv',index=False)
    print('negative gold years and year-to-date, fully defensive through the year')
    print(a[(a.gold_hold<0)&((a.fund=='GLD')|(a.year==2026))].pivot(index=['fund','year','gold_hold'],columns='key',values=['return_dec','dd']).round(5).to_string())
    print('GLD fully defensive 2006–25, geometric mean and mean gold')
    u=a[(a.fund=='GLD')&(a.year<2026)]
    print(u.groupby('key').agg({'return_dec':lambda y:np.exp(np.mean(np.log1p(y)))-1,'mean':'mean'}).round(6))
def annual_check():
    # All complete rolling 3- and 5-calendar-year periods; not independent trials.
    for k in names[1:]:
        a=sim(k)
        print(k,'as-of full account % 50/75/80+, stock-free average and share of time >=75')
        print([int(sum(a.gold>=n-1e-10)) for n in (.5,.75,.8)],round(a.gold[empty].mean(),5),round((a.gold[empty]>=.75-1e-10).mean(),5))
        y=annual(a.log);b=annual(sim('H').log)
        print('years worst/best, worst 3 and 5 calendar year rolling CAGR spreads vs H')
        print((y-b).idxmin(), (y-b).idxmax(),[(round(m.min(),6),m.idxmin(),sum(m>0)) for m in [(np.exp(y.rolling(n).mean())-np.exp(b.rolling(n).mean())).dropna() for n in [3,5]]])
        # Issuer price single-date gap, delayed cash credit, marks for active unpriced holding
        for p in [cash*0, np.maximum(0.,cash-.004*days.to_series().diff().dt.days.fillna(3)/365)]:
            h=sim(k,rf=p,sg=np.where(missing,p.loc[d].to_numpy()[:,None],stock_r))
            print('cash check',round(cagr(h.log),5),round(dd(h.log)[0],5))
if __name__=='__main__':
    all_defense()
    annual_check()
