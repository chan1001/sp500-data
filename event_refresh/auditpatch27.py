from independent27 import *
# Hypotheses for sensitivity checks only. Not a historical GICS source.
proxy={'SUN-201210':'Energy','BR-200603':'Energy','OMX-201311':'Consumer Discretionary','BLS-200612':'Communication Services','SUNEQ-201712':'Information Technology','CELG':'Health Care','ETFC':'Financials','PBI':'Industrials','SE-201702':'Energy','XRX':'Information Technology','SBNY':'Financials'}
sec.update(proxy)
approx=14.65+.4187*10600/330+.64*863/505
print(approx)
rows=[]
for k in ['base','NVR','long','NVRED']:
 for m in [1,approx/28.75]:
  x,e=simulate(k,merger={'EP-201205':m})
  rows.append([k,m,100*(x.iloc[-1]**.05-1),100*min(x/x.cummax()-1)])
  if k=='NVRED' and m==1:
   print('early',[(str(t.date()),w) for _,t,b,on,lock,enter,drift,full,w,s in e if enter and t.month==b.month])
z0=pd.DataFrame(rows,columns='model epFactor cagr mdd'.split());print(z0);z0.to_csv('auditpatch27.csv',index=False)
