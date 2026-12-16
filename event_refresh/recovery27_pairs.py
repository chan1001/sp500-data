from recovery27 import *
rows=[]
for i in entries:
 a=ends[(ends<=i)&(d[ends].month==12)][-1]
 for k in ranks(a)[0][:6]:
  x=p[i-251:i+1,k]
  if not np.isfinite(x[-64:]).all():continue
  leader=x[-1]/x[-64]>s[i]/s[i-63]
  high=x[-1]/x.max()>=s[i]/max(s[i-251:i+1]) if np.isfinite(x).all() else None
  for n in [21,63]:
   h=p[i+1:i+2+n,k]
   if len(h)!=n+1:continue
   j=np.isfinite(h).cumprod().sum()
   rows.append([d[i].date(),names[k],leader,high,n,100*(h[j-1]/h[0]-1) if j else 0,j<len(h)])
q=pd.DataFrame(rows,columns='signal stock leader high n ret gap'.split())
q.to_csv('recovery27_pairs.csv',index=False)
for k in ['leader','high']:
 for n in [21,63]:
  a=q[q.n==n].pivot_table(index='signal',columns=k,values='ret').dropna()
  v=a[True]-a[False];print(k,n,len(v),sum(v>0),v.mean(),v.median(),v.drop(v.idxmax()).mean())
print(q.gap.sum())
