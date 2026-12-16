from internal import *
paths=np.load('paths.npz');dt=d[start:];spy=s[start:]
def dd(h):
 k=np.argmin(h/np.maximum.accumulate(h));j=np.argmax(h[:k+1])
 return j,k,100*(h[k]/h[j]-1)
rows=[];clusters=[]
for tag in ['base','N']:
 v=paths[tag+'M3'];a=a21-start;b=b21-start
 for label,h in [('SPY',spy),('strategy',v)]:
  j,k,mx=dd(h[a:b+1]);print(tag,label,dt[a+j],dt[a+k],mx,100*(h[b]/h[a]-1))
 hi=trough=0
 for k in range(1,len(v)+1):
  if k==len(v) or v[k]>=v[hi]:
   r=100*(v[trough]/v[hi]-1)
   if r<=-10:
    rows.append([tag,dt[hi].date(),dt[trough].date(),dt[k].date() if k<len(v) else None,trough-hi,r,100*(spy[trough]/spy[hi]-1),dd(spy[hi:trough+1])[2]])
   hi=trough=k
  elif v[k]<v[trough]:trough=k
 for width in [21,63]:
  for threshold in [10,15,20]:
   # non-overlapping runs of dates satisfying both conditions using highest strategy close over prior width
   hits=[]
   for t in range(1,len(v)):
    l=max(0,t-width);j=l+np.argmax(v[l:t+1])
    if v[t]/v[j]<=1-threshold/100 and spy[t]/spy[j]>=.95:hits.append((j,t))
   group=[]
   for j,t in hits:
    if group and j<=group[-1][-1][1]:group[-1].append((j,t))
    else:group.append([(j,t)])
   print(tag,width,threshold,len(group))
   for g0 in group:
    j,t=min(g0,key=lambda z:v[z[1]]/v[z[0]])
    clusters.append([tag,width,threshold,dt[j].date(),dt[t].date(),100*(v[t]/v[j]-1),100*(spy[t]/spy[j]-1)])
z=pd.DataFrame(rows,columns='tag peak trough recovery sessions returnPct spyPct spyMDD'.split())
print(z[z.returnPct<=-15].round(3).to_string(index=False))
for k,f in z.groupby('tag'):
 for n in [10,15,20]:
  a=f[f.returnPct<=-n];print(k,n,len(a),sum(a.spyPct>=-5),sum(a.spyMDD>=-5))
z.to_csv('episodes.csv',index=False)
pd.DataFrame(clusters,columns='tag window threshold high low strategy spy'.split()).to_csv('clusters.csv',index=False)
