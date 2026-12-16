from regime27 import *
src27=Path('regime27.py').read_text().split('exec(dv.src')[1].split('code=Path')[0]
exec('exec(dv.src'+src27.replace("  full=ann'''","  full=ann or (limit<1 and month[i] and bool(tgt) and any(pos.get(k,0)/nav[-1]-v>limit for k,v in tgt.items()))'''"))
models=['base','NVR','long','NVRED']
def run27(k,m=12):
 dv.stage='long' if k=='long' else 'full'
 b=k=='base';e=k=='NVRED'
 run=setup(('', 'base' if b else 'N','21_45' if b else '21_40',e,int(not b),e,''),m)
 return run()[0]
def clear27():
 for f in [choose,basepick,neutral,history,ranks,series,daily_rank]:
  if hasattr(f,"cache_clear"):f.cache_clear()
def exclusion(key):
 ids=[idx[n] for n in key.split('|')];old=u[:,ids].copy()
 try:
  u[:,ids]=False;clear27()
  return [[key,k,*met(run27(k))] for k in models]
 finally:
  u[:,ids]=old;clear27()
def main():
 paths={k:run27(k) for k in models}
 assert [met(v)[0] for v in paths.values()]==[23.05,26.43,26.82,27.39]
 data=pd.DataFrame(paths,index=d[start:]);y0=np.log(data.resample('YE').last()).diff().dropna()
 y0.to_csv('final27_years.csv')
 rows=[];roll=[]
 for k,x in data.items():
  dd=x/x.cummax()-1;ix=np.r_[np.where(dd==0)[0],len(x)];j=np.argmax(np.diff(ix))
  for n in [1,3,5,10]:
   r=100*((x/x.shift(252*n))**(1/n)-1)
   roll.append([k,n,r.min(),r.idxmin().date(),r.median(),(r.dropna()<0).mean(),dd.min()*100,sum(dd<-.1),np.diff(ix)[j]-1,x.index[ix[j]].date(),x.index[ix[j+1]].date() if ix[j+1]<len(x) else 'open'])
  for kind,score in [('own',y0[k]),('common',y0.mean(axis=1)),('edge',y0[k]-y0.base)]:
   for n in [1,2,3,5]:
    omit=score.nlargest(n).index
    c=100*np.expm1(y0.drop(omit).mean())
    rows.append([k,kind,n,c[k],c.base,c[k]-c.base,','.join(map(str,omit.year))])
 pd.DataFrame(rows,columns='model method n ann baseline edge omitted'.split()).to_csv('final27_trim.csv',index=False)
 pd.DataFrame(roll,columns='model years worst trough median loss dd below10 duration peak recovery'.split()).to_csv('final27_roll.csv',index=False)
 ids=set();audit=[]
 for i in ends[(d[ends].year>=2005)&(d[ends].month==12)&(ends<end)]:
  for mode in ['base','N']:
   a,b=choose(mode,i);ids.update(a);ids.update(b)
   for k0 in a.keys()|b.keys():
    audit.append([d[i].date(),mode,names[k0],a.get(k0,0),b.get(k0,0),sect.get(names[k0],'?'),np.isfinite(p[i+1:ends[ends.searchsorted(i)+12]+1,k0]).all()])
 pd.DataFrame(audit,columns='signal model ticker AB top6 sector complete'.split()).to_csv('final27_audit.csv',index=False)
 keys=sorted(names[k] for k in ids)+['NVDA|TSLA']
 with Pool(5) as pool:res=pool.map(exclusion,keys,chunksize=1)
 f=pd.DataFrame(sum(res,[]),columns='excluded model ann dd early late'.split())
 f.to_csv('final27_drop.csv',index=False)
 print(len(ids))
if __name__=='__main__':main()
