exec(open('policy.py').read().split('rows=[];years={}')[0])
gold=pd.read_excel('gold.xlsx',sheet_name='Monthly Prices',header=None).iloc[6:,[0,69]].dropna()
gold.index=pd.PeriodIndex(gold[0].str.replace('M','-'),freq='M')
gold=gold[69].astype(float)
periods=pd.period_range('1983-01','2024-10',freq='M')
z=pd.DataFrame(index=periods)
z['r']=gold.shift(-2)/gold.shift(-1)-1
for k,v in [('3m',read('DGS3MO')),('policy',policy)]:
 m=v.resample('ME').last();m.index=m.index.to_period('M')
 z[k]=m.diff(3)<0
z['cash']=m*0
tb=read('DGS3MO').resample('ME').last();tb.index=tb.index.to_period('M')
z['cash']=tb/1200
z['excess']=z.r-z.cash
z=z.dropna()
for start,end in [(1983,2005),(2006,2024)]:
 u=z.loc[str(start):str(end)].copy()
 if end==2005:u=u.iloc[:-2]
 print('external',start,u.groupby(['3m','policy']).excess.agg(['size','mean','median']).round(5))
 print(u.groupby('3m').excess.mean())
z.to_csv('external.csv')
f=.5+.5*sig['bill']*sig['policy']
for label,u in [('joint',f),('bill',rules['billboost']),('3m',.5+.5*sig['3m']),('2y',.5+.5*sig['2y'])]:
 l,g,tr=sim(label,u,10)
 print(label,np.round(metrics(l),5),g)
mo=pd.read_csv('forward.csv',parse_dates=['date'])
joint=mo.bill*mo.policy>0
print('joint years',mo[joint].groupby(mo.date.dt.year).gld.agg(['size','mean']))
for excl in [[],[2008,2020,2025]]:
 print(mo[~mo.date.dt.year.isin(excl)].groupby(joint)[['spy','gld']].agg(['size','mean','median']))
# Stock exposure: reduce original stock weights by half at scheduled reviews only, residual split H.
W0=w.copy();reset0=reset.copy()
for k,u in [('H',0*one),('cutBill',sig['bill']),('cutPolicy',sig['policy']),('cutJoint',sig['policy']*sig['bill']),('cutRising',1-sig['bill'])]:
 w=W0*(1-.5*u[:,None])
 reset=reset0.copy()
 reset[events[1:]]|=np.any(np.abs(np.diff(w[events],axis=0))>1e-9,axis=1)
 l,g,tr=sim(k,S['H'],10)
 print(k,np.round(metrics(l),5))
w=W0;reset=reset0
# Completely flat to positive target events; following 21 trading days SPY and target path.
base=sim('H',S['H'],10)[0]
spy=x.SPY.loc[dates].values
u=np.where((w.sum(axis=1)>0)&(np.r_[0,w.sum(axis=1)[:-1]]==0))[0]
events2=pd.DataFrame([(dates[i],sig['bill'][i],sig['policy'][i],spy[i+21]/spy[i]-1,np.expm1(base[i+1:i+22].sum())) for i in u if i>0 and i+21<len(w)],columns=['start','bill','policy','spy','H'])
print(events2.groupby('bill')[['spy','H']].agg(['size','mean','median']))
events2.to_csv('entries.csv',index=False)
# rotate complete signal history on the same trading event grid, preserving autocorrelation
for k,u in [('joint',f),('bill',rules['billboost']),('MAhalf',S['MAhalf'])]:
 def edge(v):
  l,g,_=sim(k,v,10)
  m=sim('fixed',one*g/.31476,10)[0]
  return np.mean(yr(l-m))
 obs=edge(u)
 alt=[]
 for i in range(1,len(events)):
  rot=u.copy();rot[events]=np.roll(u[events],i)
  alt.append(edge(rot))
 print('rotation',k,len(alt),obs,np.mean(np.array(alt)>=obs))
# Late and early checks by market regime, with both definitions on the same dates.
for start,end in [(1983,2005),(2006,2024)]:
 d=z.loc[str(start):str(end)].copy()
 if end==2005:d=d.iloc[:-2]
 joint=d['3m']&d.policy
 print('joint in external',start,d.groupby(joint).excess.agg(['size','mean','median']))
print('joint stock returns when already exposed')
month=np.where(np.r_[True,np.diff(dates.month)!=0])[0]
mo['weight']=w[month[:-1]].sum(axis=1)
print(mo.groupby([mo.bill*mo.policy,mo.weight>0]).spy.agg(['size','mean','median']))
for k in ('bill','3m','2y'):
 for n,lag in [(63,3),(42,3),(84,3),(63,8)]:
  u=.5+.5*fall(series[k],n,lag)*fall(policy,n,lag)
  l,g,tr=sim('joint',u,10)
  m=sim('fixed',one*g/.31476,10)[0]
  print('joint stress',k,n,lag,np.round([*metrics(l)[:6],metrics(m)[0],metrics(m)[3],metrics(sim('joint',u,30)[0])[0]],5))
