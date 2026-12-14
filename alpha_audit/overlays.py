exec(open('equity.py').read().split('def observations')[0])
def overlay(k,signal,cut,route,bp=10,mode='all'):
 global w,reset,events
 scale=.9 if k=='B' else 1
 mult=np.ones(len(dates))
 if mode=='entry':
  for i in entry:
   if i>0 and signal[i]:mult[i:i+5]=0
  rev2=np.union1d(rev,np.where(np.diff(mult)!=0)[0]+1)
 else:
  rev2=rev
  for i,j in zip(rev,np.r_[rev[1:],len(D)]):
   mult[i:j]=1-cut*signal[i]*(mode!='existing' or (i>0 and weight[i-1]>0))
 w=baseW*(mult*scale)[:,None]
 reset=full|np.r_[False,(np.abs(np.diff(w,axis=0))>1e-9).any(axis=1)]
 events=np.union1d(rev2,np.flatnonzero(reset))
 gold=rrules[k].copy()
 if route=='cash':
  left=1-weight*scale;free=1-weight*mult*scale
  gold=gold*np.divide(left,free,out=one.copy(),where=free>1e-10)
 l,g,to=sim('',gold,bp)
 return l,g,to
rows=[];annual={}
for bp in (10,30):
 for k in ['H','A','B','C','N','CN','CN80']:
  base,_,_=overlay(k,one,0,'split',bp)
  for z,tg in triggers.items():
   for cut in (.25,.5):
    for route in ['cash','split']:
     l,g,to=overlay(k,tg,cut,route,bp)
     diff=yr(l-base)
     rows.append([bp,k,z,cut,route,*metrics(l),g,to,sum(diff>1e-8),sum(diff< -1e-8),np.expm1(yr(l).mean())-np.expm1(yr(base).mean())])
     if bp==10:annual[(k,z,cut,route)]=yr(l)
o=pd.DataFrame(rows,columns=['bp','gold','trigger','cut','route',*cols,'avg_g','turn','wins','loss','delta'])
o.to_csv('stock_overlay.csv',index=False)
pd.DataFrame(annual,index=range(2006,2026)).T.to_csv('stock_log.csv')
print(o.query("bp==10 and gold=='H' and cut==.25")[['trigger','route','ann','mdd','wins','loss','delta']].round(4))
print(o.query("bp==10 and cut==.25 and trigger=='both'")[['gold','route','ann','early','late','mdd','delta']].round(4))
