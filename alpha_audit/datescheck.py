exec(open('checkreg.py').read().split('for n in (42')[0])
ap=q("select datetime,year10 from 'treasury_1d_us_*.parquet' order by datetime").df().set_index('datetime').year10.dropna()
fred=src['DGS10']
for n in [0,1,2,3]:
 u=ap.loc['2016':'2025']
 y=fred.reindex(u.index-pd.Timedelta(days=n)).values
 print('calendar',n,(~np.isnan(y)).sum(),np.isclose(y,u).sum())
i=events[D[events]>=2017]
print('AP disagreement',dates[i][fall(ap)[i]!=fall(fred)[i]])
for k in [3,8]:
 for n in [0,1]:
  a=ap.copy();a.index-=pd.Timedelta(days=n)
  print('shift',k,n,sum(fall(a,63,k)[i]!=fall(fred,63,k)[i]))
z=flags()
rules={'C':z['joint'],'N':z['nominal'],'R':z['real'],'H':one*0,'C+N':(z['joint']+z['nominal'])/2,'C+R':(z['joint']+z['real'])/2,'N+R':(z['nominal']+z['real'])/2}
rows=[]
for key,v in rules.items():
 for bp in (10,30):
  f=.5+.5*v
  l,g,tr=sim('',f,bp)
  lo=0;hi=1
  for _ in range(12):
   h=(lo+hi)/2
   base,gg,_=sim('',one*h,bp)
   if gg<g:lo=h
   else:hi=h
  delta=yr(l-base)
  rows.append([key,bp,*metrics(l),g,h,metrics(base)[0],metrics(base)[5],delta[:10].mean(),delta[10:].mean(),np.delete(delta,[2,14,19]).mean()])
res=pd.DataFrame(rows,columns=['rule','bp',*cols,'avg','fixed_share','baseline','baseDD','first','last','ex3'])
res.to_csv('pair.csv',index=False);print(res[res.bp==10].round(5).to_string(index=False))
for k,ref in [('month1',read('rates')),('month3',series['3m']),('year2',series['2y']),('year10',fred)]:
 ap=q(f"select datetime,{k} from 'treasury_1d_us_*.parquet' order by datetime").df().set_index('datetime')[k].dropna()
 mapped=ap.copy();mapped.index-=pd.Timedelta(days=1)
 target=ref.reindex(mapped.index)
 print(k,len(ap),np.isclose(target,mapped).sum(),[(j,sum(fall(v)[i]!=fall(ref)[i])) for j,v in enumerate([ap,mapped])])
 for u in [ap,mapped]:
  f=fall(u)
  print(k,'joint disagreement',sum((f*sig['policy'])[i]!=(fall(ref)*sig['policy'])[i]))
for k in ['nominal','real']:
 for n in (42,63,84):
  for d in (3,8):
   v=flags(n,d)
   r,l,m=test(k,.5+.25*(v['joint']+v[k]))
   print('blend',k,n,d,round(r[2],5),round(r[7],5),round(r[2]-r[-3],5))
