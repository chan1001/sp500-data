from review_ledger import *
K=['F','H','N80','CN80']
a={k:sim(k) for k in K}
b=pd.read_csv('review_results.csv').query('scenario=="main"').set_index('key')
for k in K:assert abs(cagr(a[k].log)-b.loc[k,'cagr'])<1e-10
s=x.SPY.loc[d]; spy=s.pct_change().fillna(s.iloc[0]/x.SPY.loc[:'2005'].iloc[-1]-1)
def wealth(r):
    return np.exp(np.log1p(r).groupby(d.year).cumsum())
def episodes(y):
    h=0;low=0;out=[]
    for i,p in enumerate(y):
        if p>=y[h]:
            if y[low]/y[h]<=.9:out.append((h,low,i))
            low=h=i
        elif p<y[low]:low=i
    assert y[low]/y[h]>.9
    return out
E=episodes(s.values)
def fall(v):
    u=v/np.maximum.accumulate(v)-1
    return u.min()
rows=[];results=[]
for eq in [1,.6,0]:
    rest=eq*wealth(spy)+(1-eq)*wealth(cash.loc[d])
    for w0 in [.05,.2]:
        for k,z in a.items():
            pol=wealth(np.expm1(z.log))
            total=w0*pol+(1-w0)*rest
            l=np.log(total/total.groupby(d.year).shift().fillna(1))
            v=np.exp(l.cumsum()).values
            for start in [2006,2010]:
                r=l.loc[str(start):]
                results.append([eq,w0,k,start,cagr(r),dd(r)[0],np.sort(np.expm1(r))[:len(r)//20].mean()])
            for i,j,m in E:
                rel=v/v[i]
                q=np.where(rel[j:]>=1)[0]
                confirmed=np.where(np.convolve((rel[j:]>=1).astype(int),np.ones(21),mode='valid')==21)[0]
                stable=confirmed[0] if len(confirmed) else np.nan
                # recovery to same benchmark-date starting wealth after SPY trough
                rows.append([eq,w0,k,d[i].date(),d[j].date(),d[m].date(),s.iloc[j]/s.iloc[i]-1,rel[j]-1,fall(v[i:m+1]),q[0] if len(q) else np.nan,stable,(w0*pol/total*z.gold).iloc[i:m+1].max()])
p=pd.DataFrame(rows,columns='equity size rule peak trough end spy synchronized worst recovery stable gold'.split())
u=pd.DataFrame(results,columns='equity size rule start cagr mdd tail5'.split())
p.to_csv('portfolio_crisis.csv',index=False);u.to_csv('portfolio_summary.csv',index=False)
