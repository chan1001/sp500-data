import response_stock as rs
from response import *
@functools.lru_cache(None)
def special(kind):
 out={};on=lo=False;up=down=0;last=0
 for i in sorted(original):
  was=on;r=ratio[i];up=up+1 if r>1 else 0;down=down+1 if r<.97 else 0
  if month[i]:on=r>1
  elif not on and kind[0]=='R':
   cool,n=map(int,kind[1:].split('_'))
   if i-last>=cool and up>=n:on=True
  if down>=3 or kind[0]=='X' and r<1-int(kind[1:])/100 or kind[0]=='L' and r<1 and s[i]/s[i-1]<1-int(kind[1:])/100:on=False
  if not on:
   lo=False
   if was:last=i
  elif not was:lo=True
  if lo and short.iloc[i]>ma.iloc[i]:lo=False
  out[i]=(on,lo)
 if kind=='hold':assert out==original
 return out
def probe(spec):
 name,frac=spec
 rs.config('N','M','M','3',1)
 rs.flags=special(name) if name not in ['D3','M1','C3','DD'] else path(*name)
 for i in range(start,end):
  if rs.flags[i][0] and not original[i][0]:rs.scale[i]=frac
 rows=[];k=name+'_'+str(frac)
 for m in range(12,0,-1):
  v,t,tr,*_=rs.back(0,m)
  rows.append([k,m,*stats(v),t/20,*describe(rs.flags)])
 print(k,np.round(rows[0][2:9],2),round(np.mean([r[2] for r in rows]),2),flush=True)
 return rows
if __name__=='__main__':
 specs=[(k,1) for k in ['hold','X4','X5','X6','X7','L3','L4','L5','D3','M1','DD','C3']]+[('R'+str(n)+'_'+str(j),f) for n in [20,60] for j in [1,3] for f in [1,.5,.25]]+[('C3',.25)]
 with Pool(6) as w:res=w.map(probe,specs)
 pd.DataFrame(sum(res,[]),columns='key anchor CAGR MDD early late ex2 worst worst5 turn entry exit stop20 back20 active'.split()).round(4).to_csv('selective.csv',index=False)
