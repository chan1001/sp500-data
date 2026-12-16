from independent27 import *
import pyarrow as pa
pa.set_cpu_count(2)
pa.set_io_thread_count(2)
divs={'SPY':{'03-20':1.797,'06-18':1.90352,'09-18':1.88883},'STX':dict.fromkeys(['03-25','06-24','09-24'],.74),'MU':dict.fromkeys(['03-30','07-06','10-14'],.15),'NEM':dict.fromkeys(['03-03','05-27','09-03','11-25'],.26),'WDC':{'03-05':.125,'06-05':.15,'09-08':.15,'12-04':.175}}
def panel(adj=True):
 cols=['datetime','coin','close']
 pool=list(set(ticks)|{'GLD'})
 x=pd.concat([pd.read_parquet('/tmp/market%d.parquet'%k,columns=cols,filters=[('coin','in',pool),('datetime','>=',pd.Timestamp('2025-12-31'))]) for k in [1,0]]).pivot(index='datetime',columns='coin',values='close').loc[:'2026-12-15']
 assert x.index[0]==dates[-1]
 sp=pd.read_parquet('/tmp/market2.parquet')
 for a,k,n,b,_ in sp.itertuples(index=False,name=None):
  if k in x and x.index[0]<pd.Timestamp(a)<=x.index[-1]:x.loc[a:,k]*=n/b
 if adj:
  for k,dt in divs.items():
   for md,f in dt.items():
    t=pd.Timestamp('2026-'+md);x.loc[t:,k]*=1+f/x.loc[t,k]
 r=x/x.iloc[0];A=np.vstack([P,r.reindex(columns=ticks).values[1:]*P[-1]])
 D=dates.append(x.index[1:]);G=np.r_[z['g'],r.GLD.values[1:]*z['g'][-1]]
 return D,A,G
if __name__=='__main__':
 rows=[];ev=[]
 for adj in [True,False]:
  D,A,G=panel(adj)
  print(len(D)-len(dates),D[-1],A[-1,ix['SPY']]/P[-1,ix['SPY']]-1,flush=True)
  for k in ['base','NVR','long','NVRED']:
   x,e=simulate(k,D,A,G,False,merger={'WBD':31.01666668/30.95})
   v=x.loc['2025-12-31':];v=v/v.iloc[0];ee=[l for l in e if l[1].year==2026];ev+=ee if adj else []
   row=[k,adj,100*(v.iloc[-1]-1),100*(min(v/v.cummax())-1),str((v/v.cummax()).idxmin().date()),sum(l[7] for l in ee)]
   print(row,flush=True);rows.append(row)
 pd.DataFrame(rows,columns='model dividends returnPct drawdown trough resets'.split()).to_csv('bridge26.csv',index=False)
 pd.DataFrame(ev,columns='model signal execution on lock enter drift full equity names'.split()).to_csv('bridge26_events.csv',index=False)
