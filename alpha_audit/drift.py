import numpy as np,pandas as pd,duckdb,json
q=duckdb.connect("audit.db",read_only=True).execute
dates=pd.DatetimeIndex(q("select distinct d from r order by d").df().d)
wt=q("select d,s,w from t").df().pivot(index='d',columns='s',values='w').reindex(dates).fillna(0)
rf=q("select datetime,month1 from 'treasury_1d_us_*.parquet' order by datetime").df().set_index('datetime').month1.reindex(dates,method='ffill').shift(2).fillna(0)/36500*dates.to_series().diff().dt.days.fillna(0)
gap=q("select d,ar from a where s='GLD'").df().set_index('d').ar.reindex(dates,fill_value=0)
rr=q("select d,s,rr from r where s in (select distinct s from t)").df().pivot(index='d',columns='s',values='rr').reindex(index=dates,columns=wt.columns)
gm=q("select d,(1+gr)*coalesce(numerator/denominator,1)-1 gr from pool left join 'splits_us.parquet' on k=symbol and d=date where k='GLDM'").df().set_index('d').gr.reindex(dates)
print(gm.first_valid_index(),gm.count(),gm.abs().max())
out=[]
for start,g,name in [(2016,gap,'GLD'),(2019,gap,'GLD'),(2019,gm,'GLDM')]:
 idx=dates.year>=start
 if g[idx].isna().any():print('missing',name,g[idx].isna().sum());continue
 R=np.column_stack([rr[idx],g[idx],rf[idx]])
 W=wt[idx].values
 dd=dates[idx]
 for bp in (10,30):
  for label,f,scale in [('cash',0,1),('half',.5,1),('full',1,1),('floor',1,.9)]:
   h=np.zeros(R.shape[1]);h[-1]=1
   nav=[];gold=[];turn=0
   for i,(v,w,d) in enumerate(zip(R,W,dates[idx])):
    assert np.isfinite(v[h>1e-10]).all()
    h*=1+np.nan_to_num(v)
    total=h.sum()
    if not i or not np.allclose(w,W[i-1]) or dd[i-1].year!=d.year:
     h0=h.copy();h[:-2]=total*w*scale
     reserve=max(0,total-h[:-2].sum())
    elif dd[i-1].month!=d.month:
     h0=h.copy();reserve=h[-2:].sum()
    else:
     nav.append(total);gold.append(h[-2]/total);continue
    h[-2:]=reserve*np.array([f,1-f])
    trade=abs(h[:-1]-h0[:-1]).sum()/total
    turn+=trade;h*=1-trade*bp/10000
    nav.append(h.sum());gold.append(h[-2]/h.sum())
   n=np.r_[1,nav]
   out.append([start,name,bp,label,n[-1]**(1/(2026-start))-1,min(n/np.maximum.accumulate(n))-1,np.mean(gold),turn])
df=pd.DataFrame(out,columns='start proxy bp rule cagr mdd mean_gold turnover'.split())
df.to_csv('drift.csv',index=False);print(df.round(5).to_string(index=False))
