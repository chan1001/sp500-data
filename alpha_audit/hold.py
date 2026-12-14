exec(open('ceiling.py').read().split('out=[]')[0])
# Instrument the existing simulator to return daily exposures, with unchanged arithmetic.
code=open('cycles.py').read().split('def sim(')[1].split('rows=[];annual={}')[0]
exec('def trace('+code.replace('gold.mean(),turn','gold,turn'))
def stats(v):
 return [np.expm1(v.sum()/len(set(D[period]))),draw(v),np.sort(np.expm1(v))[:len(v)//20].mean(),np.std(v)*np.sqrt(252)]
cols=['ann','dd','tail','vol']
rows=[];yearly=[]
period=D>=2016
for bp in [10,30]:
 a,expo,_=trace('A',one,bp)
 for k in ['H','A','C','N','CN','CN80']:
  live,g,_=trace(k,rrules[k],bp)
  assert np.allclose(live,sim(k,rrules[k],bp)[0])
  rule=rrules[k].copy()
  for year in range(2016,2026):
   past=D<year
   rule[D==year]=rrules[k][0] if k in ('H','A') else g[past].sum()/expo[past].sum()
  assert min(rule)>=0 and max(rule)<=1
  matched,m,_=trace('control',rule,bp)
  ly=yr(live)[10:];my=yr(matched)[10:]
  gap=ly-my;best=gap.argmax()
  for i in range(10):
   mask=D==2016+i
   yearly.append([bp,k,2016+i,rule[mask][0],g[mask].mean(),m[mask].mean(),np.expm1(ly[i]),np.expm1(my[i]),gap[i]])
  def diff(sel):return np.expm1(ly[sel].mean())-np.expm1(my[sel].mean())
  rows.append([bp,k,*stats(live[period]),*stats(matched[period]),g[period].mean(),m[period].mean(),diff(slice(None)),diff(slice(5)),diff(slice(5,None)),sum(gap>1e-10),sum(gap< -1e-10),2016+best,diff(np.arange(10)!=best)])
z=pd.DataFrame(rows,columns=['bp','key',*cols,*['fixed_'+c for c in cols],'gold','fixed_gold','gap','early','late','wins','losses','best','omit'])
z.to_csv('hold_gold.csv',index=False)
pd.DataFrame(yearly,columns='bp key year share gold control_gold ret control_ret logdiff'.split()).to_csv('hold_year.csv',index=False)
print(z.drop(columns=['vol','fixed_vol','tail','fixed_tail']).round(5).to_string(index=False))
# Rebuild active overlays in separate namespace; only record multipliers.
ctx={'audit':{}}
src0=open('core.py').read().split('archive=pd.')[0]
exec(src0.replace('   target={k:v*o',"""   audit[str(e.date())]=(o['vol_factor'],o['stock_state'])
   target={k:v*o"""),ctx)
r=ctx['rebuild']();r.index=pd.to_datetime(r.index)
period=D>=2017
assert np.allclose(r.reindex(columns=gate.columns,fill_value=0).values,gate.values[period])
original=gate.copy()
reviews=events[period[events]]
allow=(f['nominal']==1)&(f['joint']==0)
rows=[];years=[];changes=[]
for name in ['base','vol','stock']:
 alt=original.copy()
 for i,j in zip(reviews,np.r_[reviews[1:],len(D)]):
  if name=='base' or not allow[i] or original.iloc[i].sum()==0:continue
  vf,sf=ctx['audit'][str(dates[i].date())]
  for k in original.columns[original.iloc[i].values>0]:
   factor=vf if name=='vol' else sf[k]
   if factor==.5:alt.iloc[i:j,alt.columns.get_loc(k)]*=2
  if alt.iloc[i].sum()>original.iloc[i].sum()+1e-9:
   changes.append([name,dates[i],j-i,original.iloc[i].sum(),alt.iloc[i].sum()])
 assert alt.sum(axis=1).max()<=1+1e-9
 setting(alt)
 for bp in [10,30]:
  l,g,to=trace('H',S['H'],bp)
  if bp==10:
   nav=l[period].cumsum();j=np.argmin(nav-np.maximum.accumulate(nav));print(name,'peak trough',dates[period][nav[:j+1].argmax()],dates[period][j])
  rows.append([name,bp,*stats(l[period]),alt.sum(axis=1).values[period].mean(),sum(alt.sum(axis=1)>original.sum(axis=1)+1e-9)])
  for i,v in enumerate(yr(l)[11:]):years.append([name,bp,2017+i,np.expm1(v)])
df=pd.DataFrame(rows,columns=['case','bp',*cols,'target','days'])
df.to_csv('hold_stock.csv',index=False)
a=pd.DataFrame(years,columns=['case','bp','year','ret']);a.to_csv('hold_stock_year.csv',index=False)
pd.DataFrame(changes,columns=['case','start','days','old','new']).to_csv('hold_changes.csv',index=False)
print(df.round(5));print(a.query('bp==10').pivot(index='year',columns='case',values='ret').round(4))
print('counts',len(reviews),allow[reviews].sum(),sum(allow[i] and original.iloc[i].sum()>0 for i in reviews),sum(ctx['audit'].get(str(dates[i].date()),(1,))[0]==.5 for i in reviews),len(changes))
tst=a[a.bp==10].pivot(index='year',columns='case',values='ret')
for omit in (2017,2019):
 print('omit',omit,((1+tst.drop(omit)).prod()**(1/8)-1).to_dict())
print('wins',sum(tst.stock>tst.base+1e-10),sum(tst.stock<tst.base-1e-10))
