from forensic import *
def test(m):
 row,_,v=sim(m,1,1)
 q=np.full((len(v),2),np.nan)
 for i,w in dv.book.items():
  if len(w)<2:continue
  h=p[i-63:i+1,list(w)]
  if np.isfinite(h).all():
   r=(h[1:]/h[:-1]-1)@np.array(list(w.values()))
   q[i-start]=np.std(r[-21:],ddof=1)*np.sqrt(252),np.std(r,ddof=1)*np.sqrt(252)
 daily=v[1:]/v[:-1]-1;dt=d[start:end+1]
 result=[]
 for k in [0,1]:
  a=pd.Series(q[:,k],index=dt)
  cut=a.shift().expanding(min_periods=252).quantile(.9)
  flag=(a>cut).values
  if m==12:print(k,pd.DataFrame({'risk':a,'cut':cut}).loc['2025-01-21':'2025-01-27'])
  for lag in [1,2]:
   active=np.r_[np.zeros(lag,dtype=bool),flag][:len(daily)]
   valid=np.r_[np.zeros(lag,dtype=bool),(a.notna()&cut.notna()).values][:len(daily)]
   # Upper bound before overlay expenses. Daily sleeve returns mixed with cash.
   cr=cash[start:end]/100*np.diff(dt.values).astype('timedelta64[D]').astype(int)/360
   ret=np.where(active,(daily+cr)/2,daily)
   x=np.r_[1,(1+ret).cumprod()]
   result.append([m,[21,63][k],lag,valid.sum(),active.sum(),sum(active&(daily<-.05)),sum(valid&(daily<-.05)),sum(active&(daily>.05)),sum(valid&(daily>.05)),sum(active&~np.r_[False,active[:-1]]),*met(x)[:2],*episodes(x),100*ret.min(),ret[dt.get_loc('2025-01-27')-1]*100,met(x)[0]-row[3],met(x)[1]-row[4]])
 return result
if __name__=='__main__':
 with Pool(4) as pool:r=pool.map(test,range(1,13))
 a=pd.DataFrame(sum(r,[]),columns='month window lag valid active hit loss rebound up entries ann dd deep split worst jan gain improvement'.split())
 print(a.tail(4).round(3).to_string(index=False));print(a.groupby(['window','lag']).mean().round(2).to_string())
 a.to_csv('warning.csv',index=False)
