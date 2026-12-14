exec(open('regime.py').read().split('rows=[];annual={}')[0])
import sys
sys.path.insert(0,'live2027')
from admission import evaluate
from data_gate import archived_rsi14_last
prev=frozenset();gated=[]
for d,row in W.iterrows():
 desired=row[row>0].to_dict()
 rsi={k:archived_rsi14_last(x.loc[x.index<d,k].iloc[-500:].tolist()) for k in desired if k not in prev}
 ad=evaluate(prev,desired,rsi,missing_policy='live_candidate')
 prev=ad.admitted;gated.append(ad.target)
gate=pd.DataFrame(gated,index=dates).reindex(columns=W.columns).fillna(0)
reb=pd.read_csv('rebuilt.csv',index_col=0,parse_dates=True)
u,v=gate.loc['2017':].align(reb,fill_value=0)
assert abs(u-v).max().max()<1e-9
print('defer days',((W-gate).abs().max(axis=1)>1e-9).groupby(D).sum().to_dict())
f=flags();rrules={'H':S['H'],'A':one,'B':one,'C':.5+.5*f['joint'],'N':.5+.5*f['nominal'],'CN':.5+.25*(f['joint']+f['nominal'])}
rows=[]
for label,inputw in [('archive',W),('gate',gate),('liquid',gate.mask(bad,0))]:
 w=inputw.values
 reset=np.r_[True,(abs(np.diff(w,axis=0))>1e-9).any(axis=1)|(np.diff(D)!=0)]
 events=np.where(reset|np.r_[True,np.diff(dates.month)!=0])[0]
 for k,u in rrules.items():
  l,g,to=sim(k,u,10)
  rows.append([label,k,*metrics(l),g,to])
out=pd.DataFrame(rows,columns=['case','rule',*cols,'gold','turn'])
out.to_csv('gated.csv',index=False);print(out[['case','rule','ann','mdd','omit3']].round(5).to_string(index=False))
