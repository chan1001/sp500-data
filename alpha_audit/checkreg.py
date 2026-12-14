exec(open('regime.py').read().split('rows=[];annual={}')[0])
out=[]
for n in (42,63,84):
 for d in (3,8):
  v=flags(n,d)
  for k in ['nominal','vix','joint','real','credit','stress','real5','breakeven']:
   r,_,_=test(k,.5+.5*v[k])
   out.append([n,d,*r])
b=pd.DataFrame(out,columns=['window','delay',*names]);b.to_csv('regime_grid.csv',index=False)
for k,y in b.groupby('rule'):
 print(k,np.round([y.ann.min(),y.ann.max(),y.mdd.min(),y.mdd.max(),sum(y.ann>y.fixed),sum(y.omit3>y.fixed_omit)],5))
gold=pd.read_excel('gold.xlsx',sheet_name='Monthly Prices',header=None).iloc[6:,[0,69]].dropna()
gold.index=pd.PeriodIndex(gold[0].str.replace('M','-'),freq='M')
gold=gold[69].astype(float)
def m(v):
 y=v.resample('ME').last();y.index=y.index.to_period('M');return y
z=pd.DataFrame({'r':gold.shift(-2)/gold.shift(-1)-1,'tb':m(read('DGS3MO'))/1200})
z['excess']=z.r-z.tb
for k in ['DGS10','VIXCLS','BAA10Y','DFII10']:
 y=m(src[k]).diff(3)
 z[k]=np.sign(y)*(-1 if k in ['DGS10','DFII10'] else 1)
for k in ['DGS10','VIXCLS','BAA10Y','DFII10']:
 for s,e in [('1983-01','2005-10'),('2006-01','2024-10')]:
  u=z.loc[s:e].dropna(subset=[k,'excess'])
  print(k,s,u.groupby(u[k]>0).excess.agg(['size','mean','median']).round(5).values.tolist())
z.loc['1983':'2024-10'].to_csv('rates_external.csv')
ap=q("select datetime,year10 from 'treasury_1d_us_*.parquet' order by datetime").df().set_index('datetime').year10.dropna()
i=events[D[events]>=2017]
for k in (3,8):
 for feed in [src['DGS10'],ap]:
  v=fall(feed,63,k)
  l=sim('',.5+.5*v,10)[0]
  print('AP',k,sum(v[i]!=flags()['nominal'][i]),len(i),np.expm1(yr(l)[11:].mean()))
for k in ['nominal','joint','real','vix']:
 f=.5+.5*flags()[k]
 r,l,z=test(k,f)
 delta=yr(l-z)
 ids=np.random.default_rng(35070).integers(0,20,(10000,10))
 boot=(delta[ids]+delta[(ids+1)%20]).mean(axis=1)/2
 print(k,'net log',delta.mean(),np.quantile(boot,[.025,.975]),'best',np.argsort(-delta)[:3]+2006,'exclude best',np.sort(delta)[:-3].mean())
