from regime27 import *
z=pd.read_csv('regime27.csv').set_index(['m','r','stage'])
for r in range(3):
 for h in ['full','half','long']:
  g=z.xs((r,h),level=(1,2)).drop(columns='missing')-z.xs((1,'full'),level=(1,2)).drop(columns='missing')
  print(r,h,g.ann.mean().round(3),sum(g.ann>0),sum(g.high>0),g.dd.mean().round(3),sum(g.dd>0),g.deep.sum())
e=pd.read_csv('regime27_events.csv').query('m==12').set_index(['r','stage','signal'])
ref=e.loc[1,'full']
w=ref[['defense','days','first']].copy()
for n,r,h in [('half',1,'half'),('fixed',0,'full'),('fresh',2,'full')]:
 w[n]=e.loc[r,h].whole-ref.whole
print(w.round(3).to_string());print(w.groupby(w.defense>=60).mean())
w.to_csv('regime27_dec.csv')
rows=[]
for i in ends[(ends>=start)&(ends<end-1)]:
 if not flags0[i][0]:continue
 j=ends.searchsorted(i);k=min(end,ends[j+1]+1)
 prev=[l for l in entries if l<=i]
 age=j-ends.searchsorted(prev[-1]) if prev else 999
 ann=ends[(ends<=i)&(d[ends].month==12)][-1]
 def hold(t):
  ids=ranks(t)[0][:6];v=p[i+1:k+1,ids];n=np.isfinite(v).cumprod(axis=0).sum(axis=0)
  a=[v[h-1,l]/v[0,l]-1 if h else 0 for l,h in enumerate(n)]
  return 100*np.mean(a),sum(n<len(v))
 x,m=hold(ann);y,l=hold(i)
 rows.append([d[i].date(),'return' if not age else 'early' if age<=3 else 'later',x,y,100*(s[k]/s[i+1]-1),x-y,m,l])
q=pd.DataFrame(rows,columns='date phase annual fresh spy diff gapA gapF'.split())
q.to_csv('regime27_months.csv',index=False)
for a,b in q.groupby('phase'):
 print(a,len(b),b.mean(numeric_only=True).round(3).to_list(),b['diff'].median(),(b['diff']>0).sum(),b.query('gapA==gapF==0')['diff'].mean())
