from pathlib import Path
exec(Path('stability.py').read_text().split('annual={};results=')[0])
@functools.lru_cache(None)
def factors(i):
 o,_=ranks(i);k=np.searchsorted(ends,i); assert ends[k]==i
 m=p[ends[k-12:k+1]][:,o]
 z=np.log(p[ends[k-12]:i+1,o]);r=np.diff(z,axis=0)
 t=np.arange(len(z));t=t-t.mean()
 q=(t@z)**2/((t@t)*np.sum((z-z.mean(axis=0))**2,axis=0)+1e-20)
 return dict(skip1=m[-2]/m[0],multi=m[-1]/m[-7],up=np.sum(np.diff(m,axis=0)>0,axis=0)+0.*z.sum(0),
 smooth=q,distributed=-np.sort(r,axis=0)[-5:].sum(0)/(z[-1]-z[0]+1e-12),
 accel=z[-1]-2*np.log(m[-4])+np.log(m[-7]),high=z[-1]-z.max(0),quiet=-r.std(0),daily=(r>0).sum(0)+0.*z.sum(0))
def choose_fn(method):
 @functools.lru_cache(None)
 def choose(i):
  if method=='base':return basepick(i)
  o,_=ranks(i);f=factors(i)[method];n=len(o) if method in ['skip1','multi'] else 12
  rank=pd.Series(-f[:n]).rank(method='average',na_option='bottom').values
  score=rank if method=='skip1' else rank+np.arange(n)
  if n==12:score[0]=-1
  order=np.r_[o[:n][np.argsort(score,kind='stable')],o[n:]]
  b=[];seen=set()
  for t in order:
   sector=sect.get(names[t],names[t])
   if sector not in seen:b.append(t);seen.add(sector)
   if len(b)==3:break
  return [dict(Counter(list(order[:3])+b)),dict(Counter(order[:6]))]
 return choose
def switch(fn):
 core.pick=globals()['pick']=fn;overlay.cache_clear()
methods=['base','skip1','multi','up','smooth','distributed','accel','high','quiet','daily']
if __name__=='__main__':
 rows=[];annual={}
 for method in methods:
  switch(choose_fn(method))
  for m in range(12,0,-1):
   v,turn,tr,ev,miss,unk=compare(0,m)
   if m==12 and method=='base':assert np.max(abs(v-pd.read_csv('main.csv')['0'].values))<1e-10
   annual[method+str(m)]=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
   rows.append([method,m,*stats(v),turn/20,' '.join(sorted(miss)),' '.join(sorted(unk))])
  f=pd.DataFrame(rows,columns='method month CAGR MDD early late ex2 worst worst5 turn missing unknown'.split())
  f.round(4).to_csv('quality.csv',index=False)
  pd.DataFrame(annual).to_csv('quality_years.csv')
  print(method,rows[-12],np.round(f.CAGR.iloc[-12:].mean(),2),flush=True)
