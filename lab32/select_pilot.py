import pandas as pd,hashlib,json
from pathlib import Path
p=Path('lab32')
df=pd.read_csv('lab31/results/panel.csv.gz',dtype={'cik':str})
sample=[]
for year in (2018,2024):
    a=df[(df.year==year)&df.prior&df.unique].copy()
    a['key']=a.cik.map(lambda c:hashlib.sha256(c.encode()).hexdigest())
    for g in ('financial','nonfinancial'):
        for status in [False,True]:
            b=a[(a.group==g)&(a.eligible==status)].sort_values('key').head(2)
            assert len(b)==2
            sample.extend(b.index.tolist())
assert list(df.loc[sample[:8]].cik)==[x['cik'] for x in json.load(open('lab31/pilot.json'))['results']]
b=df.loc[sample].copy();b['sample']='cell'
s=df[((df.year==2020)&df.ticker.isin(['AAPL','TSLA']))|((df.year==2024)&(df.ticker=='NVDA'))|((df.year==2022)&df.ticker.isin(['GOOGL','GOOG','AMZN']))].copy()
s['sample']='stress'
z=pd.concat([b,s])[['date','ticker','cik','group','eligible','prior','unique','sample']]
z.to_csv(p/'sample.csv',index=False)
print(z)
