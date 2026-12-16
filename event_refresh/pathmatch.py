from pathcheck import *
exec(dv.src.replace('  full=ann','  tgt={k:v*factor for k,v in tgt.items()}\n  full=ann').replace('nav.append(val)','nav.append(val);exposure.append(sum(pos.values())/val)'),dv.__dict__)
def match(m):
 a=setup(('', 'fade','21_40',0,1,0,''),m)
 def run(fn,f):
  dv.factor=f;dv.exposure=[]
  v,t,n,*_=fn()
  dd=v/np.maximum.accumulate(v)-1
  return [m,f,np.mean(dv.exposure)*100,*met(v),*episodes(v),t/20,n,100*np.sqrt(np.mean(dd**2)),max(np.diff(np.r_[np.where(dd==0)[0],len(v)])-1)]
 fade=run(a,1)
 b=setup(('', 'N','21_40',0,1,0,''),m)
 ref=run(b,1)
 lo=0;hi=1
 for j in range(12):
  mid=(lo+hi)/2
  z=run(b,mid)
  if z[2]<fade[2]:lo=mid
  else:hi=mid
 assert abs(z[2]-fade[2])<.03
 return [['ref',*ref],['fade',*fade],['flat',*z],['fixed90',*run(b,.9)]]
if __name__=='__main__':
 with Pool(6) as pool:r=pool.map(match,range(1,13))
 t=pd.DataFrame(sum(r,[]),columns='tag m factor exposure ann dd early late deep split turn resets rms underwater'.split())
 t.to_csv('pathmatch.csv',index=False)
 print(t.tail(4).round(3).to_string(index=False))
 s=t.set_index(['tag','m']);g=s.loc['fade']-s.loc['flat']
 print(g.mean().round(3), (g>0).sum())
