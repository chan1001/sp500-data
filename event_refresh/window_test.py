from pathlib import Path
exec(Path('smooth.py').read_text().split("for method in ['rank20'")[0].replace('range(i-19,i+1)','range(i-width+1,i+1)'))
res={}
for width in [1,5,10,20,40,60]:
 core.pick=globals()['pick']=make('rank20')
 overlay.cache_clear()
 v,_=sim(0,12)
 if width==1:assert np.max(abs(v-pd.read_csv('main.csv')['0'].values))<1e-10
 print(width,np.round(stats(v),2))
 res[width]=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
f=pd.DataFrame(res);f.to_csv('windows.csv')
print('diff 20 vs 1');print(((f[20]-f[1])*100).round(2))
for width in f:
 gain=np.log1p(f[width])-np.log1p(f[1]); print(width,'wins',sum(gain>1e-6),'losses',sum(gain<-1e-6),'without best relative year',np.expm1((gain.sum()-gain.max())/19))
