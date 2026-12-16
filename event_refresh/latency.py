from response import *
# Replay dated target events with the same additional delay, keeping original signal dates and rate observations
src='def delayed'+Path('calendar_audit.py').read_text().split('def compare')[1].split('def met')[0]
src=src.replace('if full or month[i]:','queue.append((full,month[i],tgt,i))\n  if len(queue)>delay:\n   full0,reb,tgt0,obs=queue.pop(0)\n  else:full0=reb=False\n  if full0 or reb:').replace('y[i-2]<y[i-65]','y[obs-2]<y[obs-65]').replace('tgt.items()} if full else','tgt0.items()} if full0 else').replace('trades+=int(full)','trades+=int(full0)').replace('old={};','queue=[];old={};')
exec(src)
def series_test(tag):
 global pick,delay
 pick=neutral if tag=='N' else basepick;switch(pick)
 rows=[];annualret={}
 for delay in [0,1,2,4,9]:
  for m in range(12,0,-1):
   v,t,*_=delayed(0,m)
   if delay==0 and m==12:assert abs(v-np.load('paths.npz')[tag+'M3']).max()<1e-9
   rows.append([tag,delay+1,m,*stats(v),t/20])
   if m==12:annualret[tag+str(delay+1)]=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
 return rows,annualret
if __name__=='__main__':
 with Pool(2) as w:res=w.map(series_test,['N','base'])
 z=pd.DataFrame(sum([a for a,b in res],[]),columns='tag execution anchor CAGR MDD early late ex2 worst worst5 turn'.split())
 z.round(5).to_csv('latency.csv',index=False)
 pd.DataFrame({k:v for a,b in res for k,v in b.items()}).to_csv('latency_year.csv')
 print(z[z.anchor==12].round(2));print(z.groupby(['tag','execution']).CAGR.mean())
