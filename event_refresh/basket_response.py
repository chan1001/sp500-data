from response import *
@functools.lru_cache(None)
def risk_path(tag,m,width):
 dates=np.unique(np.r_[ends[d.month[ends]==m],end])
 out=np.zeros(len(d))
 for a,b in zip(dates[:-1],dates[1:]):
  if b<=start:continue
  bs=neutral(a) if tag=='N' else basepick(a)
  for mode,basket in enumerate(bs):
   h=p[a-width:b,list(basket)]
   r=h[1:]/h[:-1]-1
   z=np.r_[1,np.cumprod(1+np.nan_to_num(r)@(np.array(list(basket.values()))/6))]
   dd=z[1:]/pd.Series(z).rolling(width+1,min_periods=1).max().values[1:]-1
   for i in range(max(a,start),min(b,end)):
    if int(original[i][1])==mode:out[i]=dd[i-a]
 return out
# replace partial final year not covered above with a terminal boundary
def guard(spec):
 tag,width,depth=spec;switch(neutral if tag=='N' else basepick)
 rows=[]
 for m in range(12,0,-1):
  a=risk_path(tag,m,width)
  active=False;events=0;scalar=np.ones(len(d))
  for i in range(start,end):
   if not original[i][0] or a[i]>-depth/2:active=False
   elif a[i]<-depth and not active:events+=1;active=True
   if active:scalar[i]=.5
  global scale;scale=scalar
  v,t,tr,*_=sim_guard(0,m)
  rows.append([tag,width,depth,m,*stats(v),events,t/20])
 return rows
src='def sim_guard'+Path('calendar_audit.py').read_text().split('def compare')[1].split('def met')[0]
exec(src.replace('a=evaluate(', 'wt={k:v*scale[i] for k,v in wt.items()}\n   a=evaluate('))
if __name__=='__main__':
 jobs=[(tag,w,x) for tag in ['N','base'] for w in [21,63] for x in [.10,.15,.20]]
 with Pool(6) as w:res=w.map(guard,jobs)
 z=pd.DataFrame(sum(res,[]),columns='tag window threshold anchor CAGR MDD early late ex2 worst worst5 triggers turn'.split())
 z.round(5).to_csv('basket_response.csv',index=False);print(z[z.anchor==12].round(2).to_string(index=False));print(z.groupby(['tag','window','threshold']).CAGR.mean())
