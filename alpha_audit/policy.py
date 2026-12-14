exec(open('cycles.py').read().split('rows=[];annual={}')[0])
def read(s):return pd.read_csv(s+'.csv',index_col=0,parse_dates=True).iloc[:,0].dropna()
policy=pd.concat([read('DFEDTAR'),read('DFEDTARU')])
series={'bill':rate,'policy':policy,'effective':read('DFF'),'3m':read('DGS3MO'),'2y':read('DGS2')}
def fall(v,n=63,lag=3):
 a=v.reindex(x.index,method='ffill').shift(lag)
 return (a.diff(n)<0).loc[dates].to_numpy(float)
sig={k:fall(v) for k,v in series.items()}
assert np.array_equal(sig['bill'],S['rate'])
ma=S['MA'];one=S['A']
rules={k:S[k] for k in ('F','H','A','B','MA','MAhalf')}
rules.update(fixed75=.75*one,fixed85=.85*one,**sig)
for k in ('policy','bill'):
 u=sig[k]
 rules[k+'boost']=.5+.5*u
 rules[k+'vote']=(u+ma)/2
 rules[k+'both']=.5+.5*u*ma
def yr(l):return np.bincount(D-2006,weights=l)
def draw(l):
 n=np.r_[0,l.cumsum()];return np.expm1(min(n-np.maximum.accumulate(n)))
def metrics(l):
 y=yr(l)
 return [np.expm1(z.mean()) for z in (y,y[:10],y[10:],np.delete(y,[2,14,19]),np.delete(y,[3,6,9]))]+[draw(l),np.std(l)*252**.5,np.sort(np.expm1(l))[:len(l)//20].mean()]
cols='ann early late omit3 clean mdd vol tail'.split()
rows=[];years={}
for bp in [10,30]:
 base=sim('H',S['H'],bp)[0]
 for k,f in rules.items():
  l,g,to=sim(k,f,bp)
  if bp==10:years[k]=yr(l)
  lo=0;hi=1
  if k not in ['B','F','A','H','fixed85','fixed75']:
   for _ in range(9):
    mid=(lo+hi)/2
    z,h,_=sim('static',one*mid,bp)
    if h<g:lo=mid
    else:hi=mid
   matched=metrics(z)[0]
  else:matched=np.nan
  rows.append([k,bp,*metrics(l),g,to,matched,sum(yr(l)>yr(base))])
df=pd.DataFrame(rows,columns=['key','bp',*cols,'gold','turn','matched','wins'])
df.to_csv('policy.csv',index=False)
a=pd.DataFrame(years,index=range(2006,2026));np.expm1(a).to_csv('policy_year.csv')
print(df[df.bp==10].drop(columns=['turn','bp','clean','vol']).round(4).to_string(index=False))
grid=[]
for k,v in series.items():
 for n in (42,63,84):
  for lag in (3,8):
   f=.5+.5*fall(v,n,lag)
   l,g,to=sim(k,f,10)
   avg=g/df.gold.iloc[2]
   z=sim('static',one*avg,10)[0]
   grid.append([k,n,lag,*metrics(l),g,metrics(z)[0],np.expm1(np.delete(yr(z),[2,14,19]).mean())])
b=pd.DataFrame(grid,columns=['key','n','lag',*cols,'gold','matched','omit_m'])
b.to_csv('robust.csv',index=False)
for k,u in b.groupby('key'):
 print(k,'range',u.ann.min(),u.ann.max(),'beat matched',sum(u.ann>u.matched),'ex',sum(u.omit3>u.omit_m))
print('robust',b[b.key=='bill'].round(4).to_string(index=False))
print(df[(df.bp==30)&df.key.isin(['H','A','billboost','fixed75'])][['key','ann','mdd']])
month=np.where(np.r_[True,np.diff(dates.month)!=0])[0]
rows=[]
for i,j in zip(month,month[1:]):
 rows.append([dates[i],*(f[i] for f in sig.values()),x.SPY.loc[dates[j]]/x.SPY.loc[dates[i]]-1,p.loc[dates[j]]/p.loc[dates[i]]-1,(1+rf.iloc[i+1:j+1]).prod()-1])
mo=pd.DataFrame(rows,columns=['date',*sig,'spy','gld','cash'])
mo.to_csv('forward.csv',index=False)
print(mo.groupby(['bill','policy'])[['spy','gld','cash']].agg(['size','mean']).round(5))
print(mo.groupby('bill')[['spy','gld','cash']].mean())
for k in ['billboost','A','MAhalf']:
 diff=a[k]-a.H
 print(k,'best',diff.nlargest(3).round(4).to_dict(),'worst',diff.nsmallest(3).round(4).to_dict())
 print('ex',np.expm1(a.drop([2008,2020,2025])[[k,'fixed75','H']].mean()).values)
