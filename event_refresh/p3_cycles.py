from p3_strategy import *
a=pd.read_csv('p3_random.csv')
print(a.CAGR.describe(),(a.CAGR>=24.65).sum())
results={}
for tag in ['base','neutral','p3']:
 switch(functools.partial(choose_p3,tag));v,*_=compare(0,12)
 cut=np.where(year & (d.year>=2005)&(d.year<2025))[0]+1-start
 cut=np.r_[cut,len(v)-1]
 results[tag]=v[cut[1:]]/v[cut[:-1]]-1
f=pd.DataFrame(results,index=range(2006,2026))
f['logdiff']=np.log1p(f.neutral)-np.log1p(f.base)
print((100*f).round(3));print(f.logdiff.nlargest(3).sum()/f.logdiff.sum())
f.to_csv('p3_cycles.csv')
z=pd.read_csv('p3_annual.csv',index_col=0)
for k in ['base','neutral','p3']:
 x=np.log1p(z[[k+'_normal_'+str(i) for i in range(1,13)]].values)
 print(k,np.round(np.expm1(x.mean(0))*100,2))
print('top labels')
for i in ends[(d.year[ends]>=2005)&(d.year[ends]<2025)&(d.month[ends]==12)]:
 if choose_p3('neutral',i)!=basepick(i):
  print(d[i].year,[([names[k] for k in b.elements()]) for b in [Counter(basepick(i)[0]),Counter(choose_p3('neutral',i)[0])]])
