from convergence import *
import itertools
src=dv.src.replace('full=ann or tgt!=old','''full=ann or tgt!=old
  if i+1!=skip and not full and limit<1 and month[i] and tgt and max(pos.get(k,0)/nav[-1]-z for k,z in tgt.items())>limit:
   full=True;extra.append(i+1)
  if full:resets.append(i+1)''').replace('turn+=amt/val;', '''changes={names[k]:(new.get(k,0)-pos.get(k,0))/val for k in pos.keys()|new.keys()}
   changes['GLD']=(goldval-au)/val
   orders[i+1]={k:v for k,v in changes.items() if abs(v)>1e-8}
   turn+=amt/val;''').replace('nav.append(val)','maxw.append(max(pos.values(),default=0)/val);nav.append(val)')
exec(src,dv.__dict__)
def mdd(v):return 100*(min(v/np.maximum.accumulate(v))-1)
def episodes(v):
 peak=0;out=[]
 for j in range(1,len(v)+1):
  if j==len(v) or v[j]>=v[peak]:
   k=peak+v[peak:j].argmin()
   if v[k]/v[peak]<=.80:out.append(mdd(s[start+peak:start+k+1]))
   peak=j
 return len(out),sum(x>=-5 for x in out)
def calc(job,skip=None):
 dv.skip=skip
 bits,m=job;n,v,r,e,b=bits;name=''.join(k for k,i in zip('NVRED',bits) if i) or 'base'
 run=setup((name,'N' if n else 'base','21_40' if v else '21_45',b,r,e,''),m)
 def sim(f):
  dv.orders={};dv.maxw=[];dv.extra=[];dv.resets=[]
  return run(fee=f/10000)
 a=met(sim(3)[0])[0];h=met(sim(30)[0])[0]
 x,t,tr,*_=sim(10);ret=np.diff(x)/x[:-1];q=np.array(dv.maxw)
 row=[name,m,*met(x)[:2],a,h,tr,len(dv.extra),sum(map(len,dv.orders.values())),sum(bool(z) for z in dv.orders.values()),t/20,q.max()*100,sum(q>.40),*episodes(x),100*np.mean(np.sort(ret)[:int(len(ret)*.05)]),100*ret.std()*np.sqrt(252)]
 detail=None
 if m==12 and name in ('NVRE','NVRED'):detail=x,dv.extra,dv.resets,dv.orders
 return row,detail
if __name__=='__main__':
 jobs=[(bits,m) for m in range(12,0,-1) for bits in itertools.product([0,1],repeat=5)]
 with Pool(6) as pool:
  results=list(pool.imap(calc,jobs))
 z=pd.DataFrame([i for i,j in results],columns='name month ann dd cost3 cost30 full extra legs days turnover peak over40 dd20 split es5 vol'.split())
 z.round(5).to_csv('risk5.csv',index=False)
 w={i[0]:j for i,j in results if j}
 y,_,res,_=w['NVRE'];x,ex,rs,o=w['NVRED']
 assert sorted(set(rs)-set(res))==ex and set(res)<=set(rs)
 rows=[]
 for j in ex:
  y=calc(((1,1,1,1,1),12),j)[1][0]
  k=next((l for l in res if l>j),end)
  a,b=x[j-start-1:k-start+1],y[j-start-1:k-start+1]
  rows.append([d[j].date(),d[k].date(),len(o[j]),sum(map(abs,o[j].values()))*100,100*(a[-1]/a[0]-b[-1]/b[0]),mdd(a)-mdd(b),';'.join('%s %+.3f'%(t,u*100) for t,u in sorted(o[j].items()))])
 pd.DataFrame(rows,columns='execution until legs turnover_pct gain_pp dd_pp trades_pct'.split()).round(4).to_csv('risk5_events.csv',index=False)
