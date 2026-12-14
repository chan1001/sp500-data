exec(open('overlays.py').read().split('rows=[];annual={}')[0])
a=pd.read_csv('eq_month.csv')
print(a[a.both==1][['date','weight','pqm','dd','exit']].round(4).to_string(index=False))
print('excluded',a[(a.both==1)&(~a.date.str[:4].isin(['2007','2020']))].pqm.mean())
print(pd.read_csv('eq_forward.csv').query("signal=='both'").round(4))
rows=[]
for k in ('H','CN','CN80'):
 base=overlay(k,one,0,'split')[0]
 for t in ['C','N','both']:
  for mode in ('all','existing','entry'):
   for cut in ([1] if mode=='entry' else [.25,.5]):
    l=overlay(k,triggers[t],cut,'split',mode=mode)[0]
    diff=yr(l-base); b=yr(base)
    def gap(indices):return np.expm1(yr(l)[indices].mean())-np.expm1(b[indices].mean())
    ix=np.arange(20)
    rows.append([k,t,mode,cut,metrics(l)[0],draw(l),gap(ix),gap(ix[10:]),gap(ix[~np.isin(ix,[1,14])]),gap(ix[ix!=diff.argmax()]),int(diff.argmax()+2006),min(diff),max(diff)])
    if mode=='all' and cut==.25 and t=='both':print(k,dict(zip(2006+ix[abs(diff)>1e-7],diff[abs(diff)>1e-7].round(5).tolist())))
df=pd.DataFrame(rows,columns='rule trigger mode size ann dd delta last10 omit07_20 omitbest bestyr worstlog bestlog'.split())
df.to_csv('eq_modes.csv',index=False)
print(df.query("rule=='H' and (trigger=='both' or mode=='entry')").round(5).to_string(index=False))
print(df.query("rule=='CN' and trigger=='both'").round(5).to_string(index=False))
grid=[]
for n in [42,63,84]:
 for lag in [3,8]:
  v=flags(n,lag);tg=v['joint']*v['nominal']
  for k in ['H','CN']:
   for cost in [10,30]:
    base=overlay(k,one,0,'split',cost)[0]
    l=overlay(k,tg,.25,'split',cost)[0]
    grid.append([k,n,lag,cost,metrics(l)[0]-metrics(base)[0],metrics(l)[2]-metrics(base)[2],draw(l)-draw(base),sum(tg[rev]*(weight[rev]>0))])
d=pd.DataFrame(grid,columns='rule lookback delay cost delta last10 dd_change active'.split())
d.to_csv('eq_grid.csv',index=False);print(d.query('cost==10').round(5))
