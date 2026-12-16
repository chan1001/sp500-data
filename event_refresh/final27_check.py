from final27 import *
import inspect
q=pd.read_csv('final27_audit.csv')
unknown=set(q.loc[q.sector=='?','ticker'])
missing=set(q.loc[~q.complete,'ticker'])
rows=[]
for name0 in ['reference','dropMissing','dropUnknown','gapZero','gapPlus10','sectorFirst','sectorAll']:
 if name0 in ['dropMissing','dropUnknown']:
  for _,k,r,dd,*rest in exclusion('|'.join(sorted(missing if name0=='dropMissing' else unknown))):rows.append([name0,k,r,dd])
  continue
 dv.penalty={'gapZero':0,'gapPlus10':1.1}.get(name0,1)
 src=src27.replace("  full=ann'''","  full=ann or (limit<1 and month[i] and bool(tgt) and any(pos.get(k,0)/nav[-1]-v>limit for k,v in tgt.items()))'''")
 exec('exec(dv.src.replace("bank+=pos.pop(k)","bank+=penalty*pos.pop(k)")'+src)
 old=sect.copy()
 if name0.startswith('sector'):
  for t in unknown:sect[t]='MISSING'
  if name0=='sectorFirst':
   for i in ends[(d[ends].year>=2005)&(d[ends].month==12)&(ends<end)]:
    o=ranks(i)[0]
    for t in o[:6]:
     if names[t] in unknown:sect[names[t]]=sect.get(names[o[0]],'MISSING')
 clear27()
 for k in models:rows.append([name0,k,*met(run27(k))[:2]])
 sect.clear();sect.update(old);clear27()
z0=pd.DataFrame(rows,columns='test model ann dd'.split());print(z0.pivot(index='test',columns='model',values='ann'));assert z0.iloc[3].ann==27.39;z0.to_csv('final27_check.csv',index=False)
