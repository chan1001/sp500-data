exec(open('gated.py').read().rsplit('rows=[]',1)[0])
def setting(inp):
 global w,reset,events
 w=inp.values
 reset=np.r_[True,(abs(np.diff(w,axis=0))>1e-9).any(axis=1)|(np.diff(D)!=0)]
 events=np.where(reset|np.r_[True,np.diff(dates.month)!=0])[0]
setting(gate)
for pct in (75,80,90):rrules['CN'+str(pct)]=np.minimum(rrules['CN'],pct/100)
out=[]
for k,u in rrules.items():
 l,g,tr=sim(k,u,10)
 v=sim(k,u,30)[0]
 h=np.zeros(R.shape[1]);h[-1]=1;gw=[]
 for i,j in zip(events,[*events[1:],len(w)]):
  h*=1+R[i];total=h.sum()
  if reset[i]:h[:-2]=w[i]*total*(.9 if k=='B' else 1)
  res=total-h[:-2].sum()
  h[-2:]=res*np.array([u[i],1-u[i]])
  path=np.vstack([h,(1+R[i+1:j]).cumprod(axis=0)*h])
  gw.extend(path[:,-2]/path.sum(axis=1));h=path[-1]
 assert np.isclose(np.mean(gw),g)
 out.append([k,*metrics(l),g,max(gw),sum(np.array(gw)>.90),metrics(v)[0],tr])
res=pd.DataFrame(out,columns=['rule',*cols,'gold','peak','over90','fee30','turn'])
res.to_csv('ceiling.csv',index=False);print(res[['rule','ann','mdd','gold','peak','over90','fee30']].round(5))
ep='EP-201205';i=dates.get_loc('2012-05-25');j=gate.columns.get_loc(ep)
print(gate[ep].iloc[i-1:i+2],gate[ep].iloc[i:].sum())
print('both triggers',sum(rrules['CN'][events]==1),len(events))
raw=q("select date,close from 'ref.parquet' where ticker='KMI' and date='2012-05-25'").fetchone()[1]
output=[]
for scenario in ['park','recycle','mixed0','mixed1','mixed2','mixed3','fair']:
 g=gate.copy()
 if scenario!='park':g.loc['2012-05-25':,ep]=0
 setting(g)
 if scenario=='fair':R[i,j]=(14.65+.4187*32.11+.64*1.71)/28.75-1
 if scenario.startswith('mixed'):R[i,j]=(14.65+.4187*raw+.64*int(scenario[-1]))/28.75-1
 for k in ['H','CN','A']:
  l=sim(k,rrules[k],10)[0]
  output.append([scenario,k,R[i,j],np.expm1(yr(l)[6]),metrics(l)[0]])
a=pd.DataFrame(output,columns=['scenario','rule','event','y2012','ann'])
a.to_csv('ep.csv',index=False);print(a.round(6))
