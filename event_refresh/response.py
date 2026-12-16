from frequency import *
original=flags.copy()
weekly=np.isin(np.arange(len(d)),weeks)
ratio=s/ma.values
def path(en='M',ex='3'):
 on=lo=False;up=down=0;out={}
 for i in sorted(original):
  r=ratio[i];up=up+1 if r>1 else 0;down=down+1 if r<.97 else 0
  was=on
  if month[i]:on=r>1
  elif not on and (en=='W' and weekly[i] and r>1 or en=='D' and r>1 or en=='C' and up>=3 or en=='F' and up>=5 or en=='B' and r>1.03):on=True
  if down>=(int(ex) if ex.isdigit() else 3) or ex=='W' and weekly[i] and r<=1 or ex=='D' and r<=1:on=False
  if not on:lo=False
  elif not was:lo=True
  if lo and short.iloc[i]>ma.iloc[i]:lo=False
  out[i]=on,lo
 if en=='M' and ex=='3':assert out==original
 return out
def describe(f):
 on=np.array([f[i][0] for i in range(start,end)])
 inc=np.where(np.diff(on.astype(int))>0)[0]+1
 dec=np.where(np.diff(on.astype(int))<0)[0]+1
 return [len(inc),len(dec),sum(any((dec>k)&(dec<=k+20)) for k in inc),sum(any((inc>k)&(inc<=k+20)) for k in dec),int(on.sum())]
def run(tag):
 switch(basepick if tag=='base' else neutral)
 rows=[];ann={};paths={}
 for en,ex in [('M','3'),('M','2'),('M','1'),('M','W'),('M','D'),('W','3'),('D','3'),('C','3'),('F','3'),('B','3'),('W','W'),('D','D'),('C','1'),('B','1'),('W','1'),('D','1')]:
  f=path(en,ex);q.flags=f
  v,t,tr,*_=compare(0,12)
  if en+ex=='M3':
   assert met(v)[0]==(23.05 if tag=='base' else 24.65)
   if tag=='base':assert np.max(abs(v-pd.read_csv('main.csv')['0'].values))<1e-9
  key=tag+en+ex
  ann[key]=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
  paths[key]=v
  high=compare(0,12,fee=.003)[0]
  rows.append([tag,en+ex,*stats(v),t/20,tr,*describe(f),met(high)[0]])
 return rows,ann,paths
if __name__=='__main__':
 with Pool(2) as w:res=w.map(run,['base','N'])
 z=pd.DataFrame(sum([a for a,b,c in res],[]),columns='tag mode CAGR MDD early late ex2 worst worst5 turn resets entry exit stop20 back20 active cost30'.split())
 z.round(5).to_csv('response.csv',index=False)
 pd.DataFrame({k:v for a,b,c in res for k,v in b.items()}).to_csv('response_year.csv')
 np.savez('paths.npz',**{k:v for a,b,c in res for k,v in c.items()})
 print(z[z.tag=='N'].round(2).to_string(index=False))
