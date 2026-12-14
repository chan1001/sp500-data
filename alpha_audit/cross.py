exec(open('equity.py').read().split('def observations')[0])
panel=q("select date,ticker,adj_close from 'ref.parquet' where year(date) between 1995 and 2025").df().pivot(index='date',columns='ticker',values='adj_close').dropna(subset=['SPY'])
mem=q("from 'm.parquet'").df()
def dirflag(s):
 return s.reindex(panel.index,method='ffill').shift(3).diff(63)<0
cc=dirflag(read('DGS3MO'))&dirflag(policy)
nn=dirflag(src['DGS10'])
ix=panel.index
out=[]
for y in range(1997,2026):
 j=np.where(ix.year==y)[0][0]
 b=np.where(ix.year==y-1)[0][0]
 d=ix[j-1]
 eligible=mem[(mem.start<=d)&((mem.end>d)|mem.end.isna())].ticker
 names=(panel.iloc[j-1]/panel.iloc[b-1]).reindex(eligible).dropna().sort_index().nlargest(6).index
 assert len(names)==6
 for i in np.flatnonzero((ix.year==y)&np.r_[True,np.diff(ix.month)!=0]):
  if i+21>=len(ix):continue
  u=panel.iloc[i:i+22][names]
  ok=u.notna().all().all()
  rp=(u/u.iloc[0]).mean(axis=1).values if ok else np.full(22,np.nan)
  out.append([ix[i],cc.iloc[i],nn.iloc[i],panel.SPY.iloc[i+21]/panel.SPY.iloc[i]-1,rp[-1]-1,np.min(rp/np.maximum.accumulate(rp))-1,' '.join(names)])
b=pd.DataFrame(out,columns='date C N spy top6 dd names'.split())
b.to_csv('eq_external.csv',index=False)
for early in [True,False]:
 u=b[(b.date.dt.year<2006)==early]
 print('early',early,'total',len(u),'unknown',u.top6.isna().sum())
 print(u.groupby(['C','N']).agg({'spy':['size','mean'],'top6':['count','mean','median'],'dd':'mean'}).round(4))
# daily early exits and false alarms
for k,v in triggers.items():
 active=(weight>0)&(np.arange(len(weight))<len(weight)-21)
 forward=np.array([np.any(weight[i+1:i+22]==0) for i in range(len(weight))])
 alarm=active&(v==1)
 print(k,alarm.sum(),active.sum(),forward[alarm].mean(),forward[active&~alarm].mean(),sum(any(alarm[max(0,j-21):j]) for j in exitdays))
