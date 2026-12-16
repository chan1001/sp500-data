from pathlib import Path
exec(Path('smooth.py').read_text().split("for method in ['rank20'")[0].replace('ends[j-3:j+1]','ends[j-width+1:j+1]').replace('k:v/4','k:v/width'))
res={}
for width in [1,2,3,4,5,6]:
 core.pick=globals()['pick']=make('union')
 overlay.cache_clear()
 for label,kw in [('base',{}),('top',{'top':True}),('30bp',{'fee':.003})]:
  v,_=sim(0,12,**kw)
  print(width,label,np.round(stats(v),2),flush=True)
  res[label+str(width)]=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
f=pd.DataFrame(res);f.to_csv('union_years.csv')
for width in range(2,7):
 gain=np.log1p(f['base'+str(width)])-np.log1p(f['base1']);print(width,'wins',sum(gain>1e-6),'losses',sum(gain<-1e-6),'vs fixed without worst relative year',np.expm1((gain.sum()-gain.min())/19))
for y0 in [2023,2024,2025]:
 i=d.get_loc(str(y0)+'-12-31') if str(y0)+'-12-31' in d else np.where((d.year==y0)&year)[0][0]
 width=4; print(y0,[[ (names[k],round(v/6,3)) for k,v in b.items()] for b in make('union')(i)])
