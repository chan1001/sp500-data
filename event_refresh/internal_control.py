from internal_check import *
def caps(spec):
 tag,m=spec;switch(neutral if tag=='N' else basepick)
 x=calc(tag,m);rows=[]
 for key,signals0 in checks(x).items():
  active=mask(x['on'],signals0,10)
  for treatment in ['flat','quarter','half']:
   if treatment=='flat':br.scale=np.full(end,1-.5*active.sum()/x['on'].sum())
   else:br.scale=np.where(active,.75 if treatment=='quarter' else .5,1.)
   v,t,*_=br.sim_guard(0,m)
   k=np.argmin(v/np.maximum.accumulate(v))
   trough=d[start+k].date()
   metrics=stats(v);rows.append([tag,m,key,treatment,*metrics,t/20,trough])
 return rows
if __name__=='__main__':
 with Pool(6) as w:res=w.map(caps,[('N',m) for m in range(12,0,-1)]+[('base',12)],chunksize=1)
 z=pd.DataFrame(sum(res,[]),columns='tag anchor key treatment CAGR MDD early late ex2 worst worst5 turn trough'.split())
 z.round(5).to_csv('internal_control.csv',index=False)
 print(z[(z.tag=='N')&(z.anchor==12)].round(2).to_string(index=False))
