from selective import *
def early():
 first=np.where(year&(d.year==2000))[0][0]
 for k,fn in [('N',neutral),('base',basepick)]:
  switch(fn)
  for mode in ['hold','R20_3','R60_3','R60_2','R60_4','R60_5']:
   q.flags=special(mode)
   v,*_=compare(0,12,first=first,gold=False)
   print(k,mode,[round(float(100*((v[d.searchsorted(str(b+1))-1-first]/v[d.searchsorted(str(a))-1-first])**(1/(b-a+1))-1)),3) for a,b in [(2001,2005),(2006,2025),(2001,2025)]])
def events():
 switch(neutral);f=special('R60_3')
 q.flags=original;b=compare(0,12)[0]
 q.flags=f;v=compare(0,12)[0]
 diff=np.log(v/b);cut=np.where(year&(d.year>=2005)&(d.year<2025))[0]+1-start
 cut=np.r_[cut,len(b)-1]
 print('cycles',[(2006+i,round(float(g*100),3)) for i,g in enumerate(np.diff(diff[cut])) if abs(g)>1e-8])
 def changes(state):return [i for i in range(start+1,end) if state[i][0] and not state[i-1][0]]
 for i in changes(f):
  if original[i][0]:continue
  j=next(k for k in range(i,end) if original[k][0]==f[k][0])
  print('signal',d[i].date(),d[j].date(),j-i,'caught up' if original[j][0] else 'back off',round(float((v[j+1-start]/v[i+1-start]-b[j+1-start]/b[i+1-start])*100),3))
 print('after 2020',np.max(np.abs(np.diff(diff[d.year[start:]>=2021]))))
 for k in ['M3','M1','D3','DD']:
  z=np.load('paths.npz')['N'+k]
  dd=z/np.maximum.accumulate(z)-1;t=dd.argmin()
  print(k,d[start+z[:t+1].argmax()],d[start+t],dd[t])
if __name__=='__main__':events();early()
