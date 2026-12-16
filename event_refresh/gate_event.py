from internal_cap import *
rows=[]
for tag in ['base','N']:
 for style in ['original','equal']:
  fn=neutral if tag=='N' else basepick
  choose=fn if style=='original' else design(tag,'equal')
  switch(choose)
  i=d.get_loc('2021-02-26');sel=d.get_loc('2020-12-31');w=choose(sel)[0]
  h=p[i-21:i+1,list(w)]
  vol=np.std((h[1:]/h[:-1]-1)@(np.array([w[k] for k in w])/6),ddof=1)*np.sqrt(252)
  for factor in [1,.5]:
   def mod(t,s0,m):
    out=overlay(t,s0,m)
    if t==i and m==0:return {k:v*factor/(.5 if vol>.45 else 1) for k,v in out.items()}
    return out
   q.overlay=mod;v,t,*_=compare(0,12);q.overlay=overlay
   rows.append([tag,style,vol,factor,*stats(v),100*(v[b21-start]/v[a21-start]-1),100*(min(v[a21-start:b21-start+1])/v[a21-start]-1)])
z=pd.DataFrame(rows,columns='tag style vol factor CAGR MDD early late ex2 worst worst5 end21 drop21'.split());print(z.round(5).to_string(index=False));z.to_csv('gate_event.csv',index=False)
