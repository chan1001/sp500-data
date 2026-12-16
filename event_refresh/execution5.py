from risk5 import *
fix=Path('convergence.py').read_text().split('def setup')[1].split('def trial')[0]
exec('def setup'+fix.replace("old=ordered(a,ranks(a)[0],'M_6_1')","old=(ordered(a,ranks(a)[0],'M_6_1') if tag=='N' else ranks(a)[0])"))
src2=src.replace('  adm=frozenset','  if full or month[i]: tape[i]=(full,tgt.copy(),.8 if y[i-2]<y[i-65] else .5)\n  adm=frozenset')
exec(src2,dv.__dict__)
def replay(lag,stress):
 weights={};gold=0;cashw=1;path=[1];missing=set()
 for j in range(start+1,end+1):
  cashw*=1+cash[j-1]/100*(d[j]-d[j-1]).days/360
  gold*=g[j]/g[j-1]
  for k,w in list(weights.items()):
   z=p[j,k]/p[j-1,k]
   if np.isfinite(z):weights[k]=w*z
   else:cashw+=weights.pop(k);missing.add(names[k])
  val=sum(weights.values())+cashw+gold
  if j-lag in dv.tape:
   full,tgt,frac=dv.tape[j-lag]
   net=val
   for _ in range(7):
    w={k:v*net for k,v in tgt.items()} if full else weights
    au=(net-sum(w.values()))*frac
    fee=abs(au-gold)*(.001 if not stress else .0015)
    for k in w.keys()|weights.keys():
     rate=.001 if not stress else (.006 if abs(s[j]/s[j-1]-1)>.02 or abs(p[j,k]/p[j-1,k]-1)>.05 else .002)
     fee+=abs(w.get(k,0)-weights.get(k,0))*rate
    net=val-fee
   weights=w;gold=au;cashw=net-au-sum(w.values());val=net
  path.append(val)
 x=np.array(path);dd=x/np.maximum.accumulate(x)-1
 return x,[*met(x)[:2],*episodes(x),100*min(x[1:]/x[:-1]-1),100*min(x[5:]/x[:-5]-1),max(np.diff(np.r_[np.where(dd==0)[0],len(x)])-1),' '.join(sorted(missing))]
def one(job):
 name,m=job
 run=setup((name,'N' if 'N' in name else 'base','21_40' if 'V' in name else '21_45','D' in name,int('R' in name),'E' in name,''),m)
 dv.orders={};dv.maxw=[];dv.extra=[];dv.resets=[];dv.skip=None;dv.tape={}
 v=run()[0];out=[]
 for lag,stress in [(1,0),(2,0),(3,0),(1,1),(3,1)]:
  if (lag,stress)!=(1,0) and name not in ['base','N','V','NV','NVR','NVRE','NVRED','NVE','VR','NVD']:continue
  x,stats=replay(lag,stress)
  if lag==1 and not stress:assert abs(x/v-1).max()<1e-9
  out.append([name,m,lag,stress,*stats])
 return out
if __name__=='__main__':
 with Pool(6) as pool:res=pool.map(one,pd.read_csv('risk5.csv')[['name','month']].values.tolist(),chunksize=2)
 pd.DataFrame(sum(res,[]),columns='name month lag stress ann dd deep split day week underwater missing'.split()).round(5).to_csv('execution5.csv',index=False)
