from life_eligible import *
# identical trading dates across calendar anchors. Carry the pre-period portfolio.
def path(m,tag):
 nav=np.ones(len(d));miss=[]
 for i in ends[(d[ends].year>=1997)&(d[ends].month==m)&(ends<end)]:
  a=i+1;b=min(end,ends[min(len(ends)-1,ends.searchsorted(i)+12)]+1)
  o=ranks(i)[0]
  if tag=='A':w=dict.fromkeys(o[:3],1)
  elif tag=='B':w=dict(Counter(basepick(i)[0])-Counter(o[:3]))
  elif tag in ['AB','N']:w=(basepick if tag=='AB' else neutral)(i)[0]
  else:w=dict.fromkeys({'six':o[:6],'next14':o[6:20],'twenty':o[:20],'no1':o[1:6],'all':o}[tag],1)
  ids=list(w);h=p[a:b+1,ids];ok=np.isfinite(h)
  t=np.minimum.accumulate(ok,axis=0)
  j=np.maximum.accumulate(np.where(t,np.arange(len(h))[:,None],0),axis=0)
  z=h[j,np.arange(len(ids))];z[:,~ok[0]]=1
  nav[a:b+1]=nav[a]*((z/z[0])@(np.array(list(w.values()))/sum(w.values())))
  miss.extend(names[k] for k,q in zip(ids,t[-1]) if not q)
 assert (nav>0).all()
 return pd.Series(nav,index=d),miss
rows=[];yrs={};dec=[]
for tag in ['six','next14','twenty','no1','all','A','B','AB','N']:
 xs=[]
 for m in range(1,13):
  x,miss=path(m,tag);xs.append(x)
  a=np.log(x.resample('YE').last()).diff().loc['1998':]
  yrs[tag+str(m)]=a
  r=x.loc['2005-12-30':]
  rows.append([tag,m,*[100*np.expm1(g.mean()) for g in [a.loc[:'2005'],a.loc['2006':],a.loc['2006':'2015'],a.loc['2016':]]],100*(min(r/r.cummax())-1),len(miss)])
 u0=np.log(pd.concat(xs,axis=1).resample('ME').last()).diff().loc['2006':]
 gap=u0.iloc[:,9:].mean(axis=1)-u0.iloc[:,:9].mean(axis=1)
 dec.append([tag,*list(gap.groupby(gap.index.month).mean()*100)])
q=pd.DataFrame(rows,columns='tag month prior main early late dd gaps'.split())
q.to_csv('pure.csv',index=False)
y0=pd.DataFrame(yrs);y0.to_csv('pure_logs.csv')
w=pd.DataFrame(dec,columns=['tag']+list(range(1,13)));w.to_csv('pure_month.csv',index=False)
print(w.round(2).to_string(index=False))
for t,g in q.groupby('tag'):
 print(t,(g.iloc[9:,2:6].mean()-g.iloc[:9,2:6].mean()).round(2).tolist(),g.main.round(1).tolist())
