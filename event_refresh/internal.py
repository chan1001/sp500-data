from response import *
import basket_response as br
a21=d.get_loc('2021-02-08');b21=d.get_loc('2021-03-08')
def measures(ids,w,a,b):
 h=p[a-151:b,ids];spy=s[a-151:b]
 x=pd.DataFrame(h);r=x.pct_change(fill_method=None);out={}
 for n in [20,50,100,150]:
  out['breadth'+str(n)]=(x<x.rolling(n).mean()).mean(axis=1).values
 for n in [5,10,21]:
  rr=x.pct_change(n,fill_method=None).values;sr=pd.Series(spy).pct_change(n).values
  out['rel'+str(n)]=rr@w-sr
  out['lag'+str(n)]=np.mean(rr<sr[:,None],axis=1)
  out['abs'+str(n)]=rr@w
 for n in [10,21]:
  out['corr'+str(n)]=np.mean([r[i].rolling(n).corr(r[j]).values for i in r for j in r if i<j],axis=0)
 out['vol']=pd.Series(r.values@w).rolling(10).std().values*np.sqrt(252)
 out['disp']=out['corr10']-pd.Series(out['corr10']).shift(10).values
 return {k:v[151:] for k,v in out.items()}
def calc(tag,m):
 dates=np.unique(np.r_[ends[d.month[ends]==m],end]);res={}
 on=np.zeros(end,bool);lock=on.copy()
 for i in range(start,end):on[i],lock[i]=original[i]
 for a,b in zip(dates[:-1],dates[1:]):
  if b<=start:continue
  bs=(neutral if tag=='N' else basepick)(a)
  for mode,basket in enumerate(bs):
   if not (lock[a:b]==mode).any():continue
   v=measures(list(basket),np.array(list(basket.values()))/6,a,b)
   for k,z in v.items():
    if k not in res:res[k]=np.zeros(end)
    np.copyto(res[k][a:b],z,where=lock[a:b]==mode)
 res['on']=on;res['lock']=lock
 return res
def signals(x):
 f={k:x[k]>=2/3 for k in x if k.startswith('breadth')}
 f['relative5']=x['rel5']<-.05;f['relative10']=x['rel10']<-.08;f['relative21']=x['rel21']<-.10
 f['lag']= (x['lag10']>=.75)&(x['abs10']<0)
 f['correlated']=(x['corr10']>.6)&(x['abs5']<0)
 f['surge']=(x['disp']>.3)&(x['abs5']<0)
 f['vol']=x['vol']>.45
 f['breadthLag']=f['breadth20']&f['lag']
 f['joint']= (f['relative5'].astype(int)+f['breadth20']+f['correlated']>=2)
 f['diverge']=f['relative5']&(ratio[:end]>1)&(x['abs5']<0)
 return f
def mask(on,warning,hold=10):
 active=np.zeros(end,bool);left=0
 for i in range(start,end):
  if not on[i]:left=0
  elif warning[i]:left=hold
  active[i]=left>0;left=max(0,left-1)
 return active
def test(spec):
 tag,m=spec;switch(neutral if tag=='N' else basepick)
 x=calc(tag,m);sig=signals(x);rows=[];yrs={}
 if m==12:pd.DataFrame(x,index=d[:end]).loc['2021-02-01':'2021-03-10'].to_csv('timeline_'+tag+'.csv')
 for key,warning in dict(control=np.zeros(end,bool),**sig).items():
  active=mask(x['on'],warning);br.scale=np.where(active,.5,1)
  v,t,tr,*_=br.sim_guard(0,m)
  if key=='control':
   ref=v
   if m==12:assert abs(v-np.load('paths.npz')[tag+'M3']).max()<1e-9
  v21=v[a21-start:b21-start+1];drop=100*(v21.min()/v21[0]-1)
  ids=np.where(active&~np.roll(active,1))[0];first=np.where(active[a21:b21])[0]
  date=str(d[a21+first[0]].date()) if len(first) else ''
  y=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
  yrs[tag+'_'+str(m)+'_'+key]=y
  ex21=(1+y[y.index.year!=2021]).prod()**(1/19)-1
  good=[ref[min(j+11,end)-start]<ref[j+1-start] for j in ids if j+11<=end]
  rows.append([tag,m,key,*stats(v),100*ex21,t/20,len(ids),active.sum(),np.mean(good)*100 if good else np.nan,drop,date])
 return rows,yrs
if __name__=='__main__':
 with Pool(6) as w:res=w.map(test,[(t,m) for m in range(12,0,-1) for t in ['N','base']],chunksize=1)
 f=pd.DataFrame(sum([x for x,y in res],[]),columns='tag anchor key CAGR MDD early late ex2 worst worst5 ex21 turn episodes days down10 drop21 first'.split())
 f.round(5).to_csv('internal.csv',index=False)
 pd.DataFrame({k:v for x,y in res for k,v in y.items()}).to_csv('internal_year.csv')
 print(f[(f.tag=='N')&(f.anchor==12)].round(2).to_string(index=False))
