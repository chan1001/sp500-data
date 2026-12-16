import vol_drift as dv
from vol_study import *
rows=[]
src=dv.src.replace('full=ann or tgt!=old',"""if month[i] and tgt and tgt==old and not ann:
   extra=[(names[k],pos.get(k,0)/nav[-1],z) for k,z in tgt.items() if pos.get(k,0)/nav[-1]-z>limit]
   if extra:rows.append([tag,d[i].date(),str([(name,round(float(x),4),round(float(y),4)) for name,x,y in extra])])
  full=ann or tgt!=old or (month[i] and bool(tgt) and any(pos.get(k,0)/nav[-1]-z>limit for k,z in tgt.items()))""")
exec(src)
for tag in ['base','N','B','D']:
 install(tag,'21_40');overlay=q.overlay;pick=q.pick
 limit=1;ref=drift(0,12)[0]
 limit=.05;v=drift(0,12)[0]
 def ann(x):return pd.Series(x,index=d[start:]).resample('YE').last().pct_change().dropna()
 a,b=ann(v),ann(ref);gain=np.log1p(a)-np.log1p(b)
 print(tag, (gain>1e-6).sum(),(gain<-1e-6).sum(),np.round(np.expm1(gain.drop(gain.nlargest(2).index).mean())*100,3))
 if tag=='N':print(((a-b)[gain.abs()>1e-6]*100).round(3))
pd.DataFrame(rows,columns=['tag','date','symbol_pre_target']).to_csv('drift_events.csv',index=False)
