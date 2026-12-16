from lifecycle import *
rows=[]
for j,i in enumerate(ends):
 if not 2005<=d[i].year<=2023:continue
 g=groups(i);o,rank=ranks(i)
 on=flags[i][0];state='return' if on and not flags[i-1][0] else 'on' if on else 'off'
 for horizon in [1,3,6,12]:
  t=ends[j+horizon]+1
  def ret(ids):
   h=p[i+1:t+1,list(ids)]
   l=np.isfinite(h).cumprod(axis=0).sum(axis=0)
   return np.array([h[a-1,b]/h[0,b]-1 if a else 0 for b,a in enumerate(l)]),sum(l<len(h))
  for label,ids in g.items():
   if not len(ids):continue
   gains,miss=ret(ids)
   match=np.nan
   if label=='old':
    controls=[min(g['other'],key=lambda x:abs(rank[x]-rank[k])) for k in ids]
    match=ret(controls)[0].mean()
   rows.append([str(d[i].date()),state,horizon,label,len(ids),gains.mean(),np.median(gains),miss,match,s[t]/s[i+1]-1])
f=pd.DataFrame(rows,columns='date state horizon label n gain median missing control spy'.split())
f.to_csv('life_forward.csv',index=False)
print(f[f.horizon==3].groupby('label').n.agg(['size','mean']))
print(f.groupby(['label','horizon']).gain.mean().unstack()*100)
for horizon in [1,3,6,12]:
 z=f[f.horizon==horizon];x=z.pivot(index='date',columns='label',values='gain')
 x['control']=z[z.label=='old'].set_index('date').control
 x['return']=z[z.label=='leaders'].set_index('date').state=='return'
 for a,b in [('repeat','new'),('old','leaders'),('old','control'),('old','weak')]:
  h=(x[a]-x[b]).dropna()*100;yr=h.groupby(h.index.str[:4]).mean()
  print(horizon,a,b,len(h),np.round([h.mean(),h.median(),(h>0).mean()*100,yr.iloc[:10].mean(),yr.iloc[10:].mean(),h[x.loc[h.index,'return']].mean(),x.loc[h.index,'return'].sum()],2))
