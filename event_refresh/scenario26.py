from bridge26 import *
import inspect
code=inspect.getsource(simulate)
D,A,G=panel()
out=[]
for option in ['normal','frozen','noR','noWBDboost','HOOD','etf']:
 fn=code.replace('def simulate','def alternate')
 if option=='noR':fn=fn.replace("elif enter and name!='base':current=order(t,annual_list)","elif enter and name!='base':current=annual_list if D[t].year==2026 else order(t,annual_list)")
 if option in ['HOOD','noWBDboost']:
  fn=fn.replace('current=order(t,annual_list)',"""current=order(t,annual_list)
  if enter and D[t].year==2026:
   first=[ix[k] for k in NEW]
   current=first+[k for k in current if k not in first]""")
 NEW=['WDC','MU','STX','HOOD','NEM','WBD'] if option=='HOOD' else ['WDC','MU','STX','NEM','WBD','HOOD']
 exec(fn)
 g0=G.copy()
 if option=='etf':
  q=pd.read_parquet('/tmp/market0.parquet',columns=['datetime','coin','close'],filters=[('coin','==','GLDM')]).set_index('datetime').close
  g0[len(dates):]=z['g'][-1]*q.loc[D[len(dates):]].values/85.37
 x,e=alternate('NVRED',D,A,g0,option=='frozen',merger={'WBD':31.01666668/30.95})
 v=x.loc['2025-12-31':];out.append([option,100*(v.iloc[-1]/v.iloc[0]-1),100*(min(v/v.cummax())-1)])
print(out);pd.DataFrame(out,columns='case ret dd'.split()).to_csv('scenario26.csv',index=False)
