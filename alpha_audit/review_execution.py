"""Compare order funding using the prior budget.py grid. Illustrative only."""
from pathlib import Path
# Same model, including rounding and pending orders. Replace only GLDM close
# with the unadjusted price from the issuer. Add N80 and NAV cap.
b=Path('budget.py').read_text().split('out=[]')[0]
pre='''def official_close():
 import pandas as pd
 source=pd.read_excel('gldm-archive.xlsx',sheet_name=1,usecols=[0,1])
 return pd.Series(pd.to_numeric(source.iloc[:,1],errors="coerce").values,index=pd.to_datetime(source.Date,format="%d-%b-%Y")).dropna()
raw['GLDM']=official_close().reindex(raw.index)
'''
b=b.replace("sp=q(",pre+"sp=q(")
tag="max(0,sum(h)-stocks.sum())*rrules[k][idx][i]"
assert b.count(tag)==1
b=b.replace(tag,"min("+tag+",(.5 if k=='Ncap' else 1)*sum(h))")
exec(b)
rrules['Ncap']=rrules['N']
rrules['N80']=np.minimum(.8,rrules['N'])
rows=[]
for cap in [10000,100000]:
    for bp in [10,30]:
        for method in [0,1,2]:
            for k in ['H','Ncap','N80','CN80','N']:
                y=run(reb,k,cap,bp,method,True)
                rows.append([cap,bp,method,k,*y[:-1]])
a=pd.DataFrame(rows,columns=['size','bps','funding','key',*range(2019,2026),'cagr','dd','deferred'])
a.to_csv('review_execution.csv',index=False)
c=a.pivot(index=['size','bps','funding'],columns='key',values='cagr')
print(c.round(6))
print('N80 - CN80',(c.N80-c.CN80).round(6))
print('N80 - H',(c.N80-c.H).round(6))
print('deferrals',a.pivot(index=['size','bps','funding'],columns='key',values='deferred'))
