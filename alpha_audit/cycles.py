import numpy as np,pandas as pd,duckdb,json
q=duckdb.connect('audit.db',read_only=True).execute
tt=json.load(open('targets'))['rows']
t=pd.DataFrame([(e,s,v) for _,e,w in tt if '2006'<=e<'2026' for s,v in w],columns=['d','s','v'])
t.d=pd.to_datetime(t.d)
x=q("""select date,ticker,adj_close from 'ref.parquet' where date between '2004-11-18' and '2025-12-31' and ticker in """+str(tuple(set(t.s)|{'SPY','GLD'}))).df().pivot(index='date',columns='ticker',values='adj_close').dropna(subset=['SPY'])
dates=x.loc['2006':].index
assert list(dates)==[pd.Timestamp(e) for _,e,w in tt if '2006'<=e<'2026']
W=t.pivot(index='d',columns='s',values='v').reindex(dates).fillna(0)
rr=x[W.columns].pct_change(fill_method=None).loc[dates]
bad=(rr.shift(-1).isna() & (W>0));bad.iloc[-1]=False
print('missing',bad.sum()[bad.sum()>0])
rate=pd.read_csv('rates.csv',index_col=0,parse_dates=True).iloc[:,0].dropna().reindex(x.index,method='ffill')
rf=(rate.shift(2)*rate.index.to_series().diff().dt.days/36500).loc[dates]
p=x.GLD
signals={'F':p*0,'H':p*0+.5,'A':p*0+1,'B':p*0+1,'MA':(p>p.rolling(200).mean()).astype(float),'MAhalf':.5+.5*(p>p.rolling(200).mean()),'trail':(p>.9*p.rolling(252).max()).astype(float),'mom':(p.pct_change(252)>rate.shift(2)/100).astype(float),'rate':(rate.shift(2)<rate.shift(65)).astype(float)}
S={k:v.shift().loc[dates].values for k,v in signals.items()}
R=np.column_stack([rr.fillna(0),p.pct_change().loc[dates],rf])
R[:,:-2]=np.where(rr.isna().values,rf.values[:,None],rr.values)
D=dates.year.to_numpy()
w=W.values
reset=np.r_[True,(abs(np.diff(w,axis=0))>1e-9).any(axis=1)|(np.diff(D)!=0)]
events=np.where(reset|np.r_[True,np.diff(dates.month)!=0])[0]
def sim(key,f,bp,release=False):
 scale=.9 if key=='B' else 1
 h=np.zeros(R.shape[1]);h[-1]=1
 nav=np.empty(len(w));gold=nav.copy();turn=0
 for i,j in zip(events,[*events[1:],len(w)]):
  h*=1+R[i];total=h.sum();old=h.copy()
  if reset[i]:
   h[:-2]=total*w[i]*scale
   free=max(0,total-h[:-2].sum())
  else:free=h[-2:].sum()
  h[-2]=free*f[i];h[-1]=free-h[-2]
  tr=abs(h[:-1]-old[:-1]).sum()/total;turn+=tr
  h*=1-bp*tr/10000
  path=np.vstack([h,(1+R[i+1:j]).cumprod(axis=0)*h])
  nav[i:j]=path.sum(axis=1);gold[i:j]=path[:,-2]/nav[i:j];h=path[-1].copy()
 return np.diff(np.log(np.r_[1,nav])),gold.mean(),turn
rows=[];annual={}
for bp in [10,30]:
 for k,f in S.items():
  l,g,tr=sim(k,f,bp)
  yearly=np.array([l[D==y].sum() for y in range(2006,2026)])
  if bp==10:annual[k]=yearly
  nav=np.exp(np.r_[0,l.cumsum()])
  rows.append([bp,k,*np.expm1([yearly.mean(),yearly[:10].mean(),yearly[10:].mean(),np.delete(yearly,[3,6,9]).mean()]),(nav/np.maximum.accumulate(nav)-1).min(),g,tr])
df=pd.DataFrame(rows,columns='bp key cagr early late clean dd gold turn'.split())
print(df.round(4).to_string(index=False))
df.to_csv('cycles.csv',index=False)
a=pd.DataFrame(annual,index=range(2006,2026))
np.expm1(a).to_csv('byyear.csv')
print(np.expm1(a[['F','H','A','B']]).round(3))
def yrs(l):return np.array([l[D==y].sum() for y in range(2006,2026)])
def compare(k,f):
 l,g,tr=sim(k,f,10);u=yrs(l);match=g/df.gold.iloc[2]
 v=yrs(sim('fixed',np.full(len(w),match),10)[0])
 delta=u-v
 rng=np.random.default_rng(35070)
 blocks=rng.integers(0,20,(5000,10))
 boot=(delta[blocks]+delta[(blocks+1)%20]).mean(axis=1)/2
 print(k, np.round([g,match,np.expm1(u.mean()),np.expm1(v.mean()),*np.quantile(boot,[.025,.975]),sum(delta>0),np.expm1(u[10:].mean()),np.expm1(v[10:].mean())],5))
for k in ['MA','MAhalf','rate','trail','mom']:compare(k,S[k])
for k in ['F','H','A','B','MAhalf','rate','trail']:
 l,g,tr=sim(k,S[k],10);n=l.cumsum();j=np.argmin(n-np.maximum.accumulate(n));i=n[:j+1].argmax()
 print(k,dates[i].date(),dates[j].date(),(a[k]>a.H).sum(),round(np.expm1(a[k].iloc[:-2].mean()),5))
treas=q("select datetime,month1,month3,year10 from 'treasury_1d_us_*.parquet' order by datetime").df().set_index('datetime').reindex(dates,method='ffill')
for k in treas:
 for delay in [2,7]:
  z=treas[k].shift(delay)
  f=(z<z.shift(63)).astype(float).shift().fillna(.5)
  f.iloc[:np.searchsorted(dates,pd.Timestamp('2016-05-01'))]=.5
  u=yrs(sim(k,f.values,10)[0])[11:]
  print(k,delay, np.round([np.expm1(u.mean()),np.expm1(a.H.iloc[11:].mean()),sum(u>a.H.iloc[11:])],5))
for key in ['rate','MAhalf','A']:
 for years in [[2008],[2008,2025],[2008,2020,2025],[2009,2012,2015]]:
  print('omit',key,years,np.expm1(a.drop(years)[[key,'H']].mean()).round(5).tolist())
for v in [.85,.45,.75]:
 l,g,tr=sim('fixed',np.full(len(w),v),10);n=l.cumsum()
 print('static',v,np.expm1(yrs(l).mean()),np.expm1(min(n-np.maximum.accumulate(n))),g)
for k in ['H','A','MAhalf','rate']:
 l,g,tr=sim(k,S[k],10)
 print('roll',k, np.round(np.expm1(a[k].rolling(5).mean()).min(),5),sum((a[k]-a.H).rolling(5).sum()>0))
for k,f in [('fixed85',np.full(len(w),.85)),('H',S['H']),('MAhalf',S['MAhalf']),('A',S['A']),('rate',S['rate'])]:
 l,g,tr=sim(k,f,10)
 def dd(v):
  n=np.r_[0,v.cumsum()];return np.expm1(min(n-np.maximum.accumulate(n)))
 print('tail',k,np.round([dd(l[D>=2009]),dd(l[D>=2016]),np.mean(np.sort(np.expm1(l))[:int(len(l)*.05)]),np.std(l)*np.sqrt(252)],5))
