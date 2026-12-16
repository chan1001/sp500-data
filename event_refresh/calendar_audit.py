from test import *
def compare(rule,anchor=12,fee=.001,first=start,top=False,gold=True):
 old={};adm=frozenset();pos={};au=0.;bank=1.;nav=[1.];turn=0;events=[];trades=0;missing=set();unknown=set()
 on0=lo0=False;exitday=first
 for i in range(first,end):
  on,lo=flags[i];mode=int(top or lo)
  ann=(month[i] and d[i].month==anchor) or i==first
  if not on and on0: exitday=i
  if not ann and on and not on0:
   wait=(d[i]-d[exitday]).days
   age=(d[i].year-d[sel].year)*12+d[i].month-d[sel].month
  
  enter=on and not on0
  flip=on and on0 and lo!=lo0 and not top
  def decide(j):
   wt=bases[j] if on else {}
   a=evaluate(frozenset(map(str,adm)),{str(k):v for k,v in wt.items()},{str(k):rsi(i,k) for k in wt if k not in adm},missing_policy='live_candidate')
   return {int(k):v for k,v in a.target.items() if v>0}
  if ann or month[i]:bases=[overlay(i,i if ann else sel,k) for k in range(2)]
  tgt=decide(mode)
  refresh=not ann and on and ((rule in (1,2,3,4) and enter) or (rule==5 and set(tgt)!=set(old) and bool(tgt)) or (rule in (2,3,4) and flip) or (rule==3 and tgt!=old) or (rule==4 and month[i]))
  if rule>=10:refresh=not ann and enter and (age>=rule-10 if rule<30 else wait>=rule-30)
  if ann or refresh:
   sel=np.flatnonzero(month[:i+1] & (d.month[:i+1]==anchor))[-1] if i==first else i;bases=[overlay(i,sel,k) for k in range(2)]
   tgt=decide(mode)
   if refresh:events.append((i,','.join(names[k] for k in tgt)))
   if not top:unknown.update(names[k] for k in pick(i)[0] if names[k] not in sect)
  full=ann or tgt!=old
  adm=frozenset(tgt);old=tgt;on0=on;lo0=lo
  bank*=1+cash[i]/100*(d[i+1]-d[i]).days/360
  if au:au*=g[i+1]/g[i]
  for k in list(pos):
   if np.isfinite(p[i+1,k]) and np.isfinite(p[i,k]):pos[k]*=p[i+1,k]/p[i,k]
   else:missing.add(names[k]);bank+=pos.pop(k)
  val=bank+au+sum(pos.values())
  if full or month[i]:
   share=(.8 if y[i-2]<y[i-65] else .5) if gold else 0
   net=val
   for _ in range(6):
    new={k:net*v for k,v in tgt.items()} if full else pos
    goldval=(net-sum(new.values()))*share
    amt=sum(abs(new.get(k,0)-pos.get(k,0)) for k in pos.keys()|new.keys())+abs(goldval-au)
    net=val-amt*fee
   turn+=amt/val;pos=new;au=goldval;bank=net-sum(new.values())-au;val=net
   trades+=int(full)
  nav.append(val)
 return np.array(nav),turn,trades,events,missing,unknown

def met(v):
 y=(v[-1]/v[0])**.05-1;dd=min(v/np.maximum.accumulate(v))-1
 a=v[d.get_loc('2015-12-31')-start]/v[0]
 return np.round(np.array([y,dd,a**.1-1,((v[-1]/v[0])/a)**.1-1])*100,2)
def sim(k,m,**kw):
 v,t,c,e,miss,unk=compare(k,m,first=start,**kw)
 v=v.copy()
 return v/v[0], [str(d[i].date()) for i,_ in e if i>=start]
if __name__=='__main__':
 for tag,kw in [('base',{}),('top',dict(top=True)),('free',dict(fee=0)),('noau',dict(gold=False))]:
  vs={}
  for m in range(1,13):
   v,_=sim(0,m,**kw);vs[m]=v;print(tag,m,met(v),flush=True)
  if tag=='base':
   print('baseline_diff',abs(v-pd.read_csv('main.csv')['0']).max())
   f=pd.DataFrame(vs,index=d[start:])
   a=f.resample('YE').last().pct_change().dropna()
   print('annual', (a[3]-a[12]).round(3).to_dict())
   print('win', (a[3]>a[12]+1e-6).sum())
   a.to_csv('anchor_returns.csv')
   for k in [1,2,16,19,210,300]:
    v,e=sim(k,12);
    if k==19:
     b=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
     print('stale',pd.concat([a[12],b],axis=1).loc[lambda x:x.index.year.isin([2010,2015,2018,2022,2023])])
    print('events',k,met(v),e)
   for m in [3,12]:
    x=a[m];print('ex2024',m,((1+x[x.index.year!=2024]).prod()**(1/19)-1)*100)


for m in range(1,13):
 r=[]
 for k in [0,2]:
  v,e=sim(k,m)
  r.extend([*met(v)[:2],len(e)])
 print(m,*r,flush=True)
