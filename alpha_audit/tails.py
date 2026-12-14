exec(open('gated.py').read().rsplit('rows=[]',1)[0])
w=gate.values
reset=np.r_[True,(abs(np.diff(w,axis=0))>1e-9).any(axis=1)|(np.diff(D)!=0)]
events=np.where(reset|np.r_[True,np.diff(dates.month)!=0])[0]
spy=x.SPY.pct_change().loc[dates].values
g=R[:,-2].copy()
out=[]
for k,u in rrules.items():
 l=sim(k,u,10)[0];j=(spy<-.02)&(g<-.01)
 print(k,j.sum(),np.expm1(l[j]).mean(),np.expm1(l[j]).min())
 for condition in ['gold10','both','cash','2008','2020','2022']:
  if condition in ('gold10','both'):
   h=np.zeros(R.shape[1]);h[-1]=1;stress=[]
   for i,jj in zip(events,[*events[1:],len(w)]):
    h*=1+R[i];total=h.sum()
    if reset[i]:h[:-2]=w[i]*total*(.9 if k=='B' else 1)
    left=total-h[:-2].sum();h[-2:]=left*np.array([u[i],1-u[i]])
    path=np.vstack([h,(1+R[i+1:jj]).cumprod(axis=0)*h]);h=path[-1].copy()
    stress.extend((-.10*path[:,-2]-(.07 if condition=='both' else 0)*path[:,:-2].sum(axis=1))/path.sum(axis=1))
   out.append([k,condition,np.mean(stress),np.min(stress),np.mean(np.sort(stress)[:len(stress)//20])])
  elif condition=='cash':
   R[:,-2]=R[:,-1];ll=sim(k,u,10)[0];R[:,-2]=g
   out.append([k,condition,np.expm1(ll.sum()/20),draw(ll),np.nan])
  else:
   ll=l[D==int(condition)]
   out.append([k,condition,np.expm1(ll.sum()),draw(ll),np.nan])
pd.DataFrame(out,columns=['key','case','mean_or_return','worst_or_dd','tail']).to_csv('tails.csv',index=False)
