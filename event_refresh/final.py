from test import *
for label,fee,top,gold in [('main',.001,False,True),('free',0,False,True),('expensive',.003,False,True),('top',.001,True,True),('nogold',.001,False,False)]:
 paths=[]
 for k in range(6):
  v,t,c,e,miss,unk=run(k,fee,top=top,gold=gold);paths.append(v)
  print(label,k,round(100*(v[-1]**.05-1),2),round(float(metric(v)[1]),2),round(t/20,2),c,len(e),len(unk),miss,flush=True)
 f=pd.DataFrame(np.array(paths).T,index=d[start:]);f.to_csv(label+'.csv')
 if label=='main':
  ann=f.resample('YE').last().pct_change().dropna()
  print((ann*100).round(1))
  for k in [1,2,3,4,5]:
   x=np.log1p(ann[k])-np.log1p(ann[0])
   print(k,'WLT',sum(x>1e-6),sum(x< -1e-6),sum(abs(x)<=1e-6),'exbestworst',np.exp((x.sum()-x.min()-x.max())/18)-1,'without2020',np.exp(x[x.index.year!=2020].mean())-1)
  for sub in [ann.iloc[:10],ann.iloc[10:]]:
   print('decade',((1+sub).prod()**.1-1).round(4).values)
  for i in range(start+1,end):
   if flags[i][0] and not flags[i-1][0] and d[i].year in (2016,2020):
    for j in [np.where(year[:i])[0][-1],i]:print(d[j], [names[t] for t in pick(j)[1]])
