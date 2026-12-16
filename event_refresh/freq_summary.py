import numpy as np,pandas as pd
b=pd.read_csv('frequency.csv').iloc[:12]
r=[]
for prefix in ['frequency','p3_shift','reentry']:
 f=pd.read_csv(prefix+'.csv')
 for name,h in f.groupby('tag',sort=False):
  assert all(h.month.values==b.month.values)
  own=f[f.tag=='M_6_1_keep'] if str(name).startswith('M_6_1_') else b
  r.append([prefix,name,h.iloc[0].CAGR,h.iloc[0].MDD,h.iloc[0].worst5,h.CAGR.mean(),h.CAGR.min(),h.CAGR.std(ddof=0),sum(h.CAGR.values>b.CAGR.values),sum(h.CAGR.values>own.CAGR.values),h.MDD.mean(),h.early.mean(),h.late.mean()])
out=pd.DataFrame(r,columns='experiment tag dec dd worst5 mean minimum sd winBase winOwn meanDD early late'.split())
print(out.round(2).to_string(index=False));out.to_csv('freq_summary.csv',index=False)
