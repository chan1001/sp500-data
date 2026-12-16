import pandas as pd,numpy as np
a=pd.read_csv('rankboundary_pairs.csv')
z=pd.read_csv('rankboundary.csv');y=pd.read_csv('rankboundary_years.csv',index_col=0)
rows=[]
for k,t in a.groupby('tag'):
 p=t[(t.month==12)&(t.date>='2005')];q=t[t.date>='2005'];c=q[~q.gap];e=t[(t.date<'2005')&~t.gap]
 for r in [0,1]:
  f=z[z.refresh==r].set_index(['tag','month'])
  h=f.loc[k];b=f.loc['N']
  u,v=[np.log1p(y['12_'+n+'_'+str(r)]) for n in [k,'N']]
  g=u-v
  best=g.idxmax()
  rows.append([k,r,len(p),sum(p['diff']>0),p.changedAB.sum(),len(c),sum(c['diff']>0),c['diff'].mean()*100,c['diff'].median()*100,e['diff'].mean()*100,h.ann[12],h.dd[12],sum(g>1e-7),sum(g< -1e-7),100*(np.exp(u.drop(best).mean())-np.exp(v.drop(best).mean())),(h.ann-b.ann).mean(),sum(h.ann>b.ann),sum(h.high>b.high),(h.dd-b.dd).mean()])
s=pd.DataFrame(rows,columns='rule R pairs wins AB clean win mean median prior ann dd up down ex1 avg better fee30 avgDD'.split()).round(3)
print(s.to_string(index=False));s.to_csv('rankboundary_review.csv',index=False)
