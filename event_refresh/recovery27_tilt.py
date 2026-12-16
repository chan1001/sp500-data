from regime27 import *
exec(dv.src.replace('  full=ann','''  if i==first:until=-1
  if enter and i>first:
   until=next(j for j in range(i+1,end+1) if month[j])
   weak={k for k in pick(i)[1] if p[i,k]/p[i-63,k]<=s[i]/s[i-63]}
  if i<until and tgt:
   reduced={k:v*(.5 if k in weak else 1) for k,v in tgt.items()}
   if style=='weak':tgt=reduced
   if style=='flat':
    scale=sum(reduced.values())/sum(tgt.values())
    tgt={k:v*scale for k,v in tgt.items()}
  full=ann'''),dv.__dict__)
def trial3(m):
 run=setup(('', 'N','21_40',0,1,0,''),m)
 rows=[];ev=[]
 for tag in ['full','flat','weak']:
  dv.style=tag
  x,t,n,*_=run()
  if tag=='flat':flat=x
  if tag=='weak':
   for i in entries:
    j=min([l for l in off if l>i]+[end-1])
    ev.append([m,d[i].date(),100*(x[j+1-start]/x[i-start]/(flat[j+1-start]/flat[i-start])-1)])
  rows.append([m,tag,*met(x),*episodes(x),n,t/20,met(run(fee=.003)[0])[0],met(run(gold=False)[0])[0]])
 return rows,ev
if __name__=='__main__':
 with Pool(5) as pool:r=pool.map(trial3,range(1,13))
 z=pd.DataFrame(sum([a for a,b in r],[]),columns='m tag ann dd early late deep split n turn high cash'.split())
 e=pd.DataFrame(sum([b for a,b in r],[]),columns='m signal relative'.split())
 z.to_csv('recovery27_tilt.csv',index=False)
 e.to_csv('recovery27_tilt_events.csv',index=False)
 print(z.tail(3));print(e.tail(14))
 t=z.set_index(['tag','m'])
 for k in ['flat','full']:
  h=t.loc['weak']-t.loc[k];print(k,h.mean().round(3).to_dict(),sum(h.ann>0),sum(h.dd>0))
