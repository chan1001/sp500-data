import pandas as pd
q=pd.read_csv('shelter.csv')
a=q[q.fee==.001].copy()
a['cost30']=q[q.fee==.003].ann.values
assert abs(a.ann.iloc[0]-27.39467)<.001 and abs(a.ytd.iloc[0]-12.5688)<.001
print(a.to_string(index=False))
e=pd.read_csv('shelter_events.csv')
print(e.query("signal>='2026' and policy=='cash'").round(2).to_string(index=False))
print(e.query("until<'2026' and policy=='cash'").sort_values('advantage').groupby('rule').head(1).round(2).to_string(index=False))
from bridge26 import panel,simulate
D,A,G=panel()
x,_=simulate('NVRED',D,A,G,False,merger={'WBD':31.01666668/30.95})
e['bounce']=[100*(x[b]/x[a]-1) for a,b in zip(e.fill,e.until)]
print(e.query("until<'2026' and policy=='cash' and bounce>0 and advantage<0").groupby('rule').size())
print(e.query("rule=='d10' and policy=='cash'").sort_values('advantage').iloc[[0,-1]].to_string())
