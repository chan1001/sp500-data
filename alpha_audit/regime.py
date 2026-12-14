exec(open('policy.py').read().split('rows=[];years={}')[0])
src={k:read(k) for k in ['DFII10','DFII5','T10YIE','T5YIE','BAA10Y','VIXCLS','DGS10']}
def flags(n=63,d=3):
 real,short,inf,i5,cr,vix,nom=[fall(s if i in (0,1,6) else -s,n,d) for i,s in enumerate(src.values())]
 j=fall(rate,n,d)*fall(policy,n,d)
 bear=(x.SPY<x.SPY.rolling(200).mean()).shift().loc[dates].to_numpy(float)
 return dict(joint=j,real=real,real5=short,breakeven=inf,be5=i5,credit=cr,vix=vix,nominal=nom,bear=bear,real_infl=real*inf,stress=j*cr,normal=j*(1-cr),C_real=j*real,C_bear=j*bear,C_MA=j*ma,C_vix=j*vix,vote=(j+real+cr)/3)
def test(k,f,bp=10,scale=''):
 l,g,tr=sim(scale,f,bp)
 z=sim('',one*g/G[bp],bp)[0]
 return [k,bp,*metrics(l),g,tr,metrics(z)[0],metrics(z)[3],sum(yr(l)>yr(z))],l,z
G={b:sim('',one,b)[1] for b in (10,30)}
names=['rule','bp',*cols,'gold','turn','fixed','fixed_omit','wins']
rows=[];annual={};fl=flags()
for bp in [10,30]:
 for k,f in {**{k:S[k] for k in ['F','H','A','B','MAhalf']},'fixed75':one*.75,**{k:.5+.5*v for k,v in fl.items()},'C_A':.75+.25*fl['joint'],'C_H':.5+.25*fl['joint']}.items():
  r,l,z=test(k,f,bp,k)
  if k=='B':r[-3:]=[np.nan]*3
  rows.append(r)
  if bp==10:annual[k]=yr(l)
a=pd.DataFrame(annual,index=range(2006,2026))
np.expm1(a).to_csv('regime_year.csv')
df=pd.DataFrame(rows,columns=names);df.to_csv('regime.csv',index=False)
print(df[df.bp==10].drop(columns=['bp','turn','tail','clean','vol']).round(4).to_string(index=False))
m=np.where(np.r_[True,np.diff(dates.month)!=0])[0]
z=pd.DataFrame({k:v[m[:-1]] for k,v in fl.items()},index=dates[m[:-1]])
for k in ('GLD','SPY'):
 z[k]=x[k].loc[dates].iloc[m].pct_change().values[1:]
for k in ['real','credit','breakeven','bear','MA','vix']:
 if k=='MA':z[k]=ma[m[:-1]]
 print(k,z.groupby(['joint',k])[['GLD','SPY']].agg(['size','mean']).round(4).to_numpy().tolist())
z.to_csv('regimes_monthly.csv')
