from pathcheck import *
rows=[]
for i in ends[(d[ends].month==12)&(d[ends].year>=1997)&(ends<end)]:
 j=ends.searchsorted(i)
 for n in range(4):
  a=ends[j+3*n];b=min(end,ends[j+3*n+3]+1)
  for k in ranks(i)[0][:6]:
   if not np.isfinite(p[a-149:a+1,k]).all():continue
   h=p[a+1:b+1,k];length=np.isfinite(h).cumprod().sum()
   rows.append([d[i].year+1,n+1,names[k],fading(a,k),h[length-1]/h[0]-1 if length else 0,s[b]/s[a+1]-1,length<len(h)])
x=pd.DataFrame(rows,columns='year quarter stock fade ret spy gap'.split())
x.to_csv('pathage.csv',index=False)
for z in [x[x.year>=2006],x[x.year<2006]]:
 t=z.groupby(['year','quarter'])[['ret','spy']].mean()
 t['adv']=t.ret-t.spy
 print(t.groupby('quarter').mean().round(4),t.adv.gt(0).groupby('quarter').sum())
 for u in [z,z[~z.gap]]:
  m=u.pivot_table(index=['year','quarter'],columns='fade',values='ret').dropna()
  g=m[True]-m[False];print(len(g),sum(g>0),g.mean(),g.median())
