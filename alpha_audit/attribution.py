import pandas as pd,numpy as np
d=pd.read_csv('budget.csv')
prior=pd.read_csv('fills.csv').query("case=='RSI' and whole==1")
z=d.merge(prior,left_on=['rule','capital','bp','method'],right_on=['rule','capital','bp','wait'])
print(len(z));assert len(z)==24 and np.allclose(z.cagr_x,z.cagr_y)
d['pre25']=(1+d.loc[:,'2019':'2024']).prod(axis=1)**(1/6)-1
s=d.query('capital==100000 and bp==10')
print(s.pivot(index='rule',columns='method',values='pre25').round(5))
a=s.set_index(['rule','method'])
for k in ['H','CN','CN80']:
 x=a.loc[k].loc[:,'2019':'2025']
 v=np.log1p(x.loc[0])-np.log1p(x.loc[1])
 print(k, v.iloc[-1]/v.sum(),(x.loc[2]>x.loc[1]).sum())
