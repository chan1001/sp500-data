from execution5 import *
for n in ['base','NV','NVRED']:
 one((n,12))
 for lag in [1,3]:
  x,_=replay(lag,0)
  j=(x[1:]/x[:-1]).argmin()+start+1
  print(n,lag,d[j],[(d[i],{names[k]:round(v,3) for k,v in t.items()}) for i,(f,t,_) in dv.tape.items() if f and i+lag<j][-1])
  peak=0
  for i in range(1,len(x)+1):
   if i==len(x) or x[i]>=x[peak]:
    k=peak+x[peak:i].argmin()
    if x[k]/x[peak]<.8 and mdd(s[start+peak:start+k+1])>=-5:print(d[start+peak],d[start+k],100*(x[k]/x[peak]-1),mdd(s[start+peak:start+k+1]))
    peak=i
