import pandas as pd,numpy as np
z=pd.read_csv('vol_study.csv');assert len(z)==864
b=z[z.rule=='21_45'].set_index(['tag','anchor'])
records=[]
for k,h in z.groupby('rule'):
 a=h.set_index(['tag','anchor']);delta=a.drop(columns='rule')-b.drop(columns='rule')
 dec=delta.loc[(slice(None),12),:]
 records.append([k,*[delta[x].mean() for x in ['CAGR','MDD','ex21','worst5']],(delta.CAGR>0).sum(),(delta.MDD>0).sum(),((delta.CAGR>0)&(delta.MDD>0)).sum(),dec.CAGR.mean(),delta.CAGR.groupby(level=1).mean().drop(12).mean()])
x=pd.DataFrame(records,columns='rule dCAGR dDD dex21 dworst5 wins safer both dDec others'.split());print(x.round(3).to_string(index=False));x.to_csv('vol_summary.csv',index=False)
y=pd.read_csv('vol_years.csv',index_col=0)
for k in ['21_40','two','steps','target','fast']:
 a=y['N-12-'+k];r=y['N-12-21_45'];diff=np.log1p(a)-np.log1p(r)
 print(k,'earnings',((a-r)[diff.abs()>.00001]*100).round(2).to_dict())
 print('omit2',np.expm1(np.log1p(pd.DataFrame({'ref':r,'new':a}).drop(diff.nlargest(2).index)).mean())*100)
