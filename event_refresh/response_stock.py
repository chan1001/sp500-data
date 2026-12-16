from response import *
src=Path('calendar_audit.py').read_text().split('def compare')[1].split('def met')[0]
src='def back'+src.replace('if ann or month[i]:bases=', 'if ann or month[i] or weekly[i] or cadence.startswith("D"):bases=').replace('overlay(i,','adjust(i,').replace('refresh=not ann and on and ((', 'refresh=not ann and (month[i] and (cadence=="rotateM" or (cadence=="rotateQ" and d[i].month%3==0))) or not ann and on and ((').replace('a=evaluate(', 'wt={k:v*scale[i] for k,v in wt.items()} if scale[i]!=1 else wt\n   a=evaluate(').replace('if not top:unknown','if not top:unknown')
exec(src)
@functools.lru_cache(None)
def components(sel,mode,tag):
 b=(neutral if tag=='N' else basepick)(sel)[mode];ids=list(b);w=np.array(list(b.values()))/6
 a=p[:,ids]
 valid=np.isfinite(a)
 clean=np.where(valid,a,0.)
 cs=np.vstack([np.zeros(len(ids)),clean.cumsum(0)])
 n=np.vstack([np.zeros(len(ids)),valid.cumsum(0)])
 ma150=(cs[150:]-cs[:-150])/150
 stock=np.zeros_like(a)
 stock[149:]=np.where(n[150:]-n[:-150]==150,np.where(a[149:]<ma150,.5,1.),0)
 rr=np.zeros_like(a);rr[1:]=np.nan_to_num(a[1:]/a[:-1]-1)
 return ids,w,stock,rr
@functools.lru_cache(None)
def risk(t,sel,mode,tag):
 ids,w,stock,rr=components(sel,mode,tag)
 vol=np.std((rr[t-20:t+1]*(w*(stock[t]>0))).sum(1),ddof=1)*np.sqrt(252)
 return .5 if vol>.45 else 1.
lastm=ends[np.maximum(0,np.searchsorted(ends,np.arange(len(d)),side='right')-1)]
lastw=weeks[np.maximum(0,np.searchsorted(weeks,np.arange(len(d)),side='right')-1)]
def adjust(i,sel,mode):
 m=lastm[i];t=i if cadence.startswith('D') else max(m,lastw[i]) if cadence.startswith('W') else m
 stockday=m if cadence.endswith('vol') else t
 volday=m if cadence.endswith('ma') else t
 ids,w,stock,rr=components(sel,mode,tag)
 mul=risk(volday,sel,mode,tag)
 vals=w*stock[stockday]*mul
 return {k:float(v) for k,v in zip(ids,vals) if v}
def config(key,cad,en,ex,frac):
 global tag,cadence,scale,flags,pick
 tag=key;cadence=cad;pick=neutral if key=='N' else basepick
 flags=path(en,ex);scale=np.ones(len(d))
 if frac<1:
  for i in range(start,end):
   if flags[i][0] and not original[i][0]:scale[i]=frac
def job(spec):
 key,cad,en,ex,frac=spec;config(*spec);v,t,tr,*_=back(0,12)
 name='_'.join(map(str,spec))
 if cad=='M' and en+ex=='M3':
  assert np.max(np.abs(v-np.load('paths.npz')[key+'M3']))<1e-8
 hi=back(0,12,fee=.003)[0]
 a=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
 row=[name,*stats(v),t/20,tr,met(hi)[0]]
 print(name,np.round(row[1:],2),flush=True)
 return row,a
if __name__=='__main__':
 specs=[(k,c,'M','3',1) for k in ['base','N'] for c in ['M','Wma','Dma','Wvol','Dvol','Wall','Dall','rotateQ','rotateM']]
 specs += [('N','M',en,'3',frac) for en in ['D','W','C','F','B'] for frac in [.25,.5]]
 specs += [('N',c,en,'3',1) for c in ['Dma','Dvol','Dall'] for en in ['C','D']]
 with Pool(5) as w:res=w.map(job,specs)
 pd.DataFrame([r for r,a in res],columns='name CAGR MDD early late ex2 worst worst5 turn resets cost30'.split()).round(5).to_csv('response_stock.csv',index=False)
 pd.DataFrame({r[0]:a for r,a in res}).to_csv('response_stock_year.csv')
