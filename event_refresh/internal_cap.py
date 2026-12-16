from internal import *
def design(tag,style):
 @functools.lru_cache(None)
 def choose(i):
  b=(basepick if tag=='base' else neutral)(i);orig=b[0];w=Counter(orig)
  if style=='equal':w=Counter({k:6/len(w) for k in w})
  elif style=='blend':w=Counter({k:(w[k]+b[1].get(k,0))/2 for k in w.keys()|b[1].keys()})
  else:
   limit=1.5 if style!='single' else 1.
   ok,rep=history(i);confirmed=set(ranks(i)[0][:6][ok&rep])
   for k in w:
    if style!='confirm' or k not in confirmed:w[k]=min(limit,w[k])
   if style!='reserve':
    for k in b[1]:
     if k not in w:w[k]=0
    rem=6-sum(w.values())
    while rem>1e-9:
     keys=[k for k in w if w[k]<limit-1e-10];delta=rem/len(keys)
     for k in keys:w[k]=min(w[k]+delta,limit)
     rem=6-sum(w.values())
  return [{k:v for k,v in w.items() if v>1e-10},b[1]]
 return choose
def job(spec):
 tag,style=spec;switch(design(tag,style));r=[]
 for m in range(12,0,-1):
  v,t,*_=compare(0,m)
  y=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
  ex21=(1+y[y.index.year!=2021]).prod()**(1/19)-1
  r.append([tag,style,m,*stats(v),100*ex21,t/20,100*(min(v[a21-start:b21-start+1])/v[a21-start]-1)])
 return r
if __name__=='__main__':
 with Pool(6) as w:res=w.map(job,[(t,k) for t in ['N','base'] for k in ['equal','blend','spread','reserve','confirm','single']])
 z=pd.DataFrame(sum(res,[]),columns='tag style anchor CAGR MDD early late ex2 worst worst5 ex21 turn drop21'.split())
 z.round(5).to_csv('internal_cap.csv',index=False)
 print(z[z.anchor==12].round(2).to_string(index=False));print(z.groupby(['tag','style']).CAGR.mean())
