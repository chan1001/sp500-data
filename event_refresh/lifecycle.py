import quality as q
from quality import *
@functools.lru_cache(None)
def groups(i):
 j=np.searchsorted(ends,i);assert ends[j]==i
 o,_=ranks(i)
 count=np.sum([ranks(t)[1][o]<=6 for t in ends[j-12:j]],axis=0)
 top=np.arange(len(o))<6; above=p[i,o]>p[i-149:i+1,o].mean(0)
 return {k:o[v] for k,v in dict(new=top&(count==0),repeat=top&(count>0),old=(~top)&(count>0)&above,weak=(~top)&(count>0)&~above,other=(~top)&(count==0)&above,leaders=top).items()}
def baskets(o):
 seen=set();b=[]
 for x in o:
  sec=sect.get(names[x],names[x])
  if sec not in seen:seen.add(sec);b.append(x)
  if len(b)==3:break
 return [dict(Counter(list(o[:3])+b)),dict(Counter(o[:6]))]
upfn=choose_fn('up')
@functools.lru_cache(None)
def select(method,i):
 j=np.searchsorted(ends,i);o,_=ranks(i);g=groups(i)
 def blend(parts):
  ans=[]
  for mode in [0,1]:
   a=Counter()
   for w,part in parts:
    for x,v in part[mode].items():a[x]+=v*w
   ans.append({k:v for k,v in a.items() if k in o})
  return ans
 if method=='base':return basepick(i)
 if method=='up':return upfn(i)
 if method in ['pool','poolup','quarter','halfpool']:
  if method=='halfpool':return blend([(.5,basepick(i)),(.5,select('pool',i))])
  fn=upfn if method=='poolup' else basepick
  return blend([(.25,fn(ends[j-h])) for h in ([0,3,6,9] if method=='quarter' else range(4))])
 if '+' in method:
  a,b=method.split('+');return blend([(.5,select(a,i)),(.5,select(b,i))])
 if method in ['relative','sector']:
  ratio=p[i,o]/p[ends[j-12],o]
  sectors=np.array([sect.get(names[x],'?') for x in o])
  med=pd.Series(ratio).groupby(sectors).transform('median').values
  med[sectors=='?']=np.median(ratio)
  return baskets(o[np.argsort(-ratio*(med if method=='sector' else 1/med),kind='stable')])
 if method=='votes':
  score=sum(np.maximum(0,7-ranks(t)[1][o]) for t in ends[j-3:j+1])
  return baskets(o[np.argsort(-score,kind='stable')])
 if method=='pair':
  first=list(o[:3])+list(g['old'][:3])
 else:first=list(g[method])
 return baskets(first+[x for x in o if x not in first])
plans=['base','new','repeat','old','pair','votes','pool','halfpool','poolup','quarter','relative','sector','base+old','pool+old','pool+repeat','pool+new','pool+relative','pool+sector']
def runone(method):
 switch(functools.partial(select,method))
 rows=[];annual={}
 for m in range(12,0,-1):
  v,turn,tr,ev,miss,unk=compare(0,m)
  if method=='base' and m==12:assert abs(v-pd.read_csv('main.csv')['0']).max()<1e-9
  annual[method+'_'+str(m)]=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
  rows.append([method,m,*stats(v),turn/20,' '.join(sorted(miss)),' '.join(sorted(unk))])
 print(method, np.round(rows[0][2:9],2),np.mean([r[2] for r in rows]),flush=True)
 return rows,annual
if __name__=='__main__':
 from multiprocessing import Pool
 rows=[];annual={}
 with Pool(5) as pool:
  for r,a in pool.imap(runone,plans):
   rows+=r;annual.update(a)
   pd.DataFrame(rows,columns='method month CAGR MDD early late ex2 worst worst5 turn missing unknown'.split()).round(5).to_csv('life.csv',index=False)
   pd.DataFrame(annual).to_csv('life_years.csv')
