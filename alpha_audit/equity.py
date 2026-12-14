exec(open('ceiling.py').read().split('out=[]')[0])
baseW=w.copy();rev=events.copy();full=reset.copy()
weight=w.sum(axis=1)
triggers={'bill':sig['bill'],'policy':sig['policy'],'C':f['joint'],'N':f['nominal'],'both':f['joint']*f['nominal']}
spy=x.SPY
dist=(spy/spy.rolling(200).mean()-1).shift().loc[dates].values
vol=(spy.pct_change().rolling(21).std()*np.sqrt(252)).shift().loc[dates].values
returns=spy.pct_change().loc[dates].values
entry=np.where((weight>0)&(np.r_[0,weight[:-1]]==0))[0]
exitdays=np.where((weight==0)&(np.r_[0,weight[:-1]]>0))[0]
months=np.where(np.r_[True,np.diff(dates.month)!=0])[0]
def observations(ix,H):
 rows=[]
 for i in ix:
  if weight[i]==0 or i+H>=len(dates):continue
  sel=w[i]>0
  if rr.iloc[i+1:i+1+H,sel].isna().any().any():continue
  z=np.cumprod(1+R[i+1:i+H+1,:-2][:,sel],axis=0)@(w[i,sel]/weight[i])
  z=np.r_[1,z]
  rows.append([dates[i],dates[i+H],weight[i],dist[i],vol[i],*(v[i] for v in triggers.values()),z[-1]-1,min(z/np.maximum.accumulate(z))-1,np.prod(1+returns[i+1:i+1+H])-1,int((weight[i+1:i+1+H]==0).any())])
 return pd.DataFrame(rows,columns=['date','end','weight','trend','vol',*triggers,'pqm','dd','spy','exit'])
rows=[]
for h in (5,21,63):
 a=observations(months,h)
 for k in triggers:
  for b,z in a.groupby(k):
   rows.append([h,k,b,len(z),z.pqm.mean(),z.pqm.median(),z.dd.mean(),(z.dd<=-.1).mean(),z.spy.mean(),z.exit.mean()])
 if h==21:
  a.to_csv('eq_month.csv',index=False)
  print(a.groupby(['C','N']).pqm.agg(['size','mean','median']))
  print('warnings')
  for k in triggers:
   print(k,[(j,int(sum(triggers[k][exitdays-j])),len(exitdays)) for j in (5,21)])
b=pd.DataFrame(rows,columns='horizon signal on n mean median dd crash spy exit'.split())
b.to_csv('eq_forward.csv',index=False)
print(b[b.horizon==21].round(4).to_string(index=False))
en=observations(entry[entry>0],21)
en.to_csv('eq_entries.csv',index=False)
print(en[['date','C','N','pqm']].round(4))
# Past outcomes only. Expanding linear forecasts, no parameter selection
res=[]
for h in [5,21,63]:
 a=observations(months,h)
 for outcome in ['pqm','dd','crash','exit']:
  a['crash']=(a.dd<=-.1).astype(int)
  y=a[outcome].values
  for sigs in [[],['C'],['N'],['C','N'],['C','N','both'],['bill','policy','N']]:
   X=np.column_stack([np.ones(len(a)),a[['weight','trend','vol']+sigs]])
   err=[]
   for i,d in enumerate(a.date):
    if d.year<2016:continue
    use=a.end<d
    yhat=X[i]@np.linalg.lstsq(X[use],y[use],rcond=None)[0]
    if outcome in ['exit','crash']:yhat=np.clip(yhat,0,1)
    err.append((yhat-y[i])**2)
   if not sigs:ref=np.mean(err)
   res.append([h,outcome,'+'.join(sigs) or 'base',len(err),ref,1-np.mean(err)/ref if ref else np.nan])
scores=pd.DataFrame(res,columns='days outcome add n base_mse gain'.split())
scores.to_csv('eq_predict.csv',index=False)
print(scores.pivot(index=['days','outcome'],columns='add',values='gain').round(4))
