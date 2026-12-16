from internal import *
def checks(x):
 f=signals(x);a=f['relative10'];b=x['lag10']>=.75;c=f['breadth20']
 return {'rel':a,'joint':f['joint'],'wide':a&b,'broad':a&c,'all':a&c&b,'healthy':a&b&(ratio[:end]>1),'sync':a&b&(x['corr10']>.4)}
def test2(spec):
 tag,m=spec;switch(neutral if tag=='N' else basepick)
 x=calc(tag,m);rows=[];alerts=[];y={}
 br.scale=np.ones(end)
 ref=br.sim_guard(0,m)[0]
 for k,warn in checks(x).items():
  for length in [5,10,20]:
   active=mask(x['on'],warn,length)
   br.scale=np.where(active,.5,1)
   v,t,tr,*_=br.sim_guard(0,m)
   ids=np.where(active&~np.roll(active,1))[0]
   z=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
   y[tag+'_'+str(m)+'_'+k+str(length)]=z
   rows.append([tag,m,k,length,*stats(v),100*((1+z[z.index.year!=2021]).prod()**(1/19)-1),t/20,len(ids),active.sum(),100*(min(v[a21-start:b21-start+1])/v[a21-start]-1)])
   if length!=10:continue
   for j in ids:
    if j+11>end:continue
    u=ref[j+1-start:j+12-start];vv=v[j+1-start:j+12-start]
    alerts.append([tag,m,k,d[j].date(),100*(u.min()/u[0]-1),100*(u[-1]/u[0]-1),100*(vv[-1]/vv[0]-u[-1]/u[0])])
 return rows,alerts,y
if __name__=='__main__':
 with Pool(6) as w:res=w.map(test2,[('N',m) for m in range(12,0,-1)]+[('base',12)],chunksize=1)
 z=pd.DataFrame(sum([a for a,b,c in res],[]),columns='tag anchor key hold CAGR MDD early late ex2 worst worst5 ex21 turn episodes days drop21'.split())
 z.round(5).to_csv('internal_check.csv',index=False)
 pd.DataFrame(sum([b for a,b,c in res],[]),columns='tag anchor key date min10 ret10 diff10'.split()).to_csv('warnings.csv',index=False)
 pd.DataFrame({k:v for a,b,c in res for k,v in c.items()}).to_csv('internal_check_year.csv')
 print(z[(z.tag=='N')&(z.anchor==12)].round(2).to_string(index=False))
