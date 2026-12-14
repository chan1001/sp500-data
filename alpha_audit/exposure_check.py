exec(open('exposure.py').read().split('rows=[];annual=[]')[0])
from itertools import combinations
paths={k:calc(k,10,2006,'GLD') for k in keys}
for k in ['N','CN','N80','CN80','Ncap']:
 l,g,_=paths[k]
 a=l-paths['H'][0]
 t=np.r_[False,g[:-1]>=.75-1e-9]
 print(k,'share 75+',a[t].sum()/a.sum(),'episodes',len(spans(g>.9999999)))
for k,v in [('N80','CN80'),('N','CN'),('N80','H'),('Ncap','H')]:
 d=yr(paths[k][0]-paths[v][0])
 print(k,v,np.round(d,4),sum(d>1e-7),sum(d< -1e-7))
 idx=np.random.default_rng(35070).integers(0,20,(10000,10))
 print('log block',np.quantile(((d[idx]+d[(idx+1)%20])/2).mean(axis=1),[.025,.975]))
# Frozen macro signal and historical sequence: attenuate GLD excess log return vs short cash
orig=R[:,-2].copy()
out=[]
for fraction in [0,.5,1]:
 R[:,-2]=np.expm1(np.log1p(R[:,-1])+fraction*(np.log1p(orig)-np.log1p(R[:,-1])))
 for k in keys:
  l,g,c=calc(k,10,2006,'GLD')
  out.append((k,fraction,np.expm1(l.sum()/20),draw(l)))
R[:,-2]=orig
df=pd.DataFrame(out,columns=['key','fraction','cagr','dd'])
print(df.pivot(index='key',columns='fraction',values='cagr').round(5))
df.to_csv('exposure_stress.csv',index=False)
# Prior 42/63/84 x 3/8 grid, no ranking or retuning
stress=[]
for n in [42,63,84]:
 for lag in [3,8]:
  z=flags(n,lag)
  rrules['N']=.5+.5*z['nominal']
  rrules['N80']=.5+.3*z['nominal']
  rrules['CN80']=np.minimum(.8,.5+.25*(z['joint']+z['nominal']))
  rrules['Ncap']=rrules['N']
  for k in ['N','N80','CN80','Ncap']:
   l,g,c=calc(k,10,2006,'GLD')
   stress.append((n,lag,k,np.expm1(l.sum()/20),draw(l),max(g)))
df=pd.DataFrame(stress,columns=['n','lag','key','cagr','dd','peak'])
df.to_csv('exposure_grid.csv',index=False)
print(df.groupby('key')[['cagr','dd','peak']].agg(['min','max']).round(5))
