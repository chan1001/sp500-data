from execution5 import *
exec(src2.replace('  bank*=', '  if pos: book[i]=({k:w/nav[-1] for k,w in pos.items()})\n  bank*='),dv.__dict__)
def sim(m,order,gate):
 run=setup(('NV','N','21_40',0,1,0,''),m)
 fn=dv.pick;dates=ends[d.month[ends]==m]
 def ov(i,sel,mode):
  ann=dates[dates<=sel][-1]
  w=fn(sel if order else ann)[mode]
  u=fn(sel if gate else ann)[mode]
  ids=[k for k in u if np.isfinite(p[i-149:i+1,k]).all()]
  h=p[i-21:i+1,ids]
  vol=np.std((h[1:]/h[:-1]-1)@np.array([u[k]/6 for k in ids]),ddof=1)*np.sqrt(252)
  return {k:v/6*(.5 if vol>.4 else 1)*(.5 if p[i,k]<p[i-149:i+1,k].mean() else 1) for k,v in w.items() if np.isfinite(p[i-149:i+1,k]).all()}
 dv.overlay=ov
 dv.orders={};dv.maxw=[];dv.extra=[];dv.resets=[];dv.skip=None;dv.tape={};dv.book={}
 v,t,tr,ev,*_=run()
 assert all(month[i] for i,_ in ev)
 dd=v/np.maximum.accumulate(v)-1
 z=np.r_[np.where(dd==0)[0],len(v)];j=np.argmax(np.diff(z))
 yret=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
 return [m,order,gate,*met(v)[:2],*episodes(v),sum(dd<0)/len(v)*100,sum(dd<=-.10),np.sqrt(np.mean(dd**2))*100,np.diff(z)[j]-1,d[start+z[j]].date(),d[min(end,start+z[j+1])].date(),*met(v)[2:]],yret,v
def inspect(v):
 rows=[]
 for i,w in dv.book.items():
  a=list(w);h=p[i-63:i+1,a];x=h[1:]/h[:-1]-1
  if len(a)<2 or not np.isfinite(x).all():continue
  corr=np.corrcoef(x.T)[np.triu_indices(len(a),1)].mean()
  r=x@np.array(list(w.values()))
  rows.append([d[i+1],corr,r[-21:].std(ddof=1)*np.sqrt(252),r.std(ddof=1)*np.sqrt(252),max(w.values()),sum(w.values()),v[i+1-start]/v[i-start]-1])
  if str(d[i+1].date())=='2025-01-27':
   for k,f in w.items():
    ret=p[i+1,k]/p[i,k]-1
    print(names[k],f,ret,f*ret)
   print('spy',s[i+1]/s[i]-1)
 q=pd.DataFrame(rows,columns='day corr vol21 vol63 peak total ret'.split()).set_index('day')
 print(q.nsmallest(5,'ret').round(4))
 print('prior percentile',q.iloc[:-1].loc[:'2025-01-27'].rank(pct=True).iloc[-1])
 for col in ['corr','vol21','vol63','peak']:
  prior=q[col].shift(1).expanding(min_periods=252).quantile(.9)
  valid=prior.notna();hit=q[col]>prior
  print(col,valid.sum(),hit.sum(),q[valid].nsmallest(10,'ret').index.isin(q[hit].index).sum(),sum((q.ret<-.05)&hit),sum((q.ret<-.05)&valid))
 q.nsmallest(20,'ret').to_csv('forensic_tail.csv')
if __name__=='__main__':
 old=pd.read_csv('execution5.csv').query('lag==1 and stress==0').set_index(['name','month'])
 rows=[];yr={}
 for m in range(1,13):
  for a,b in itertools.product([0,1],repeat=2):
   row,yret,v=sim(m,a,b);rows.append(row)
   if a==b:assert row[3]==old.loc[('NVR' if a else 'NV',m),'ann']
   if m==12:
    yr[str(a)+str(b)]=yret
    if a==b==1:inspect(v)
 q=pd.DataFrame(rows,columns='month order gate ann dd deep split under_pct below10 rms longest peak recovered early late'.split())
 print(q.tail(4).round(3).to_string(index=False));print(q.groupby(['order','gate']).mean(numeric_only=True).round(3).to_string())
 q.to_csv('forensic.csv',index=False)
 y0=pd.DataFrame(yr);print(y0[(y0.max(axis=1)-y0.min(axis=1))>1e-6]);y0.to_csv('forensic_year.csv')
