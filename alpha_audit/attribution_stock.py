exec(open('overlays.py').read().split('rows=[];annual={}')[0])
out=[]
for k in ['H','CN','CN80']:
 base=overlay(k,one,0,'split')[0]
 for pct in [.25,.50]:
  cash=overlay(k,triggers['both'],pct,'cash')[0]
  joint=overlay(k,triggers['both'],pct,'split')[0]
  d=yr(joint-base)
  boot=np.random.default_rng(123).integers(0,20,(10000,10))
  lo,hi=np.quantile(((d[boot]+d[(boot+1)%20])/2).mean(1),[.025,.975])
  print(k,pct,'gains',np.round([metrics(cash)[0]-metrics(base)[0],metrics(joint)[0]-metrics(cash)[0],lo,hi],5))
  for y in range(20):
   if abs(d[y])>1e-8:out.append([k,pct,2006+y,*np.expm1([yr(z)[y] for z in [base,cash,joint]]),d[y]])
pd.DataFrame(out,columns='key fraction year base cash split log_gap'.split()).to_csv('eq_annual.csv',index=False)
a=pd.read_csv('eq_month.csv').query('both==1')
for k in ['H','CN','CN80']:
 v=rrules[k][rev];z=(weight[rev]>0)&(triggers['both'][rev]==1)
 s=weight[rev][z]
 for c in [0,.25,.5]:
  g=(1-s*(1-c))*v[z]
  print(k,c,'mean_target stock gold;mean shock gold-10 stocks+10; gold+5 stocks-10',np.round([(s*(1-c)).mean(),g.mean(),(.1*s*(1-c)-.1*g).mean(),(-.1*s*(1-c)+.05*g).mean()],4))
