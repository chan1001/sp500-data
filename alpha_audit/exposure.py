exec(open('ceiling.py').read().split('out=[]')[0])
for pc in (80,90):rrules['N'+str(pc)]=np.minimum(rrules['N'],pc/100)
rrules.update(Ncap=rrules['N'],CN80cap=rrules['CN80'])
keys=['H','A','B','C','N','N90','N80','CN','CN80','Ncap','CN80cap']
gm=q("select d,(1+gr)*coalesce(numerator/denominator,1)-1 gr from pool left join 'splits_us.parquet' on k=symbol and d=date where k='GLDM'").df().set_index('d').gr.reindex(dates)
assert gm[D>=2019].notna().all() and gm[D>=2019].abs().max()<.15
def spans(mask):
 idx=np.flatnonzero(np.diff(np.r_[False,mask,False]))
 return list(zip(idx[::2],idx[1::2]))
def calc(key,bp,start,etf):
 scale=.9 if key=='B' else 1
 r=R.copy()
 if etf=='GLDM':r[:,-2]=gm
 s=np.searchsorted(D,start)
 assert s in events and reset[s]
 e=events[events>=s]
 h=np.zeros(r.shape[1]);h[-1]=1
 a=np.zeros_like(r)
 for i,j in zip(e,np.r_[e[1:],len(r)]):
  h*=1+r[i];total=h.sum();old=h.copy()
  if reset[i]:h[:-2]=total*w[i]*scale
  free=max(0,total-h[:-2].sum())
  h[-2]=min(free*rrules[key][i],total*(.5 if key.endswith('cap') else 1))
  h[-1]=free-h[-2]
  fee=abs(h[:-1]-old[:-1]).sum()/total*bp/10000
  h*=1-fee
  a[i]=h
  a[i+1:j]=(1+r[i+1:j]).cumprod(axis=0)*h
  h=a[j-1].copy()
 a=a[s:];nav=a.sum(axis=1);g=a[:,-2]/nav;c=a[:,-1]/nav
 l=np.diff(np.log(np.r_[1,nav]))
 if not key.endswith('cap') and start==2006:assert np.allclose(l,sim(key,rrules[key],bp)[0],atol=1e-12)
 return l,np.clip(g,0,1),c
rows=[];annual=[];episodes=[];segments=[]
for start,etf in [(2006,'GLD'),(2019,'GLD'),(2019,'GLDM')]:
 d=dates[D>=start];years=2026-start
 for key in keys:
  l,g,c=calc(key,10,start,etf)
  l30=calc(key,30,start,etf)[0]
  if key=='H':ref=l
  grp=lambda v: np.bincount(d.year-start,weights=v)
  ann=lambda v:np.expm1(v.sum()/years)
  stock=1-g-c;empty=stock<1e-9
  dur=lambda mask:max([j-i for i,j in spans(mask)]+[0])
  full=g>=1-1e-9;high=g>=.75-1e-9
  worst=0
  for i,j in spans(empty):
   a=l[i+1:min(j+1,len(l))]
   worst=min(worst,draw(a))
   if start==2006:episodes.append([key,d[i].date(),d[j-1].date(),j-i,g[i:j].mean(),np.expm1(a.sum()),draw(a)])
  for typ,mask in [('full',full),('75+',high)]:
   for i,j in spans(mask):
    if start==2006:
     z=l[i+1:min(j+1,len(l))]
     segments.append([key,typ,d[i].date(),d[j-1].date(),j-i,np.expm1(z.sum()),draw(z)])
  extra=grp(l-ref);b=extra.argmax()
  if start==2006:
   for y,x1,x2 in zip(range(start,2026),grp(l),grp(ref)):annual.append([key,y,np.expm1(x1),np.expm1(x2),x1-x2])
  rows.append([start,etf,key,ann(l),ann(l30),draw(l),l.std()*252**.5,np.sort(np.expm1(l))[:len(l)//20].mean(),g.mean(),g.max(),high.sum(),dur(high),full.sum(),dur(full),empty.sum(),g[empty].mean(),worst,sum(extra>1e-8),start+b,np.expm1(np.delete(grp(l),b).mean())-np.expm1(np.delete(grp(ref),b).mean()),np.expm1(grp(l)[:10].mean()),np.expm1(grp(l)[-10:].mean()),-.1*g.max(),-.2*g.max(),((l-ref)[1:]*empty[:-1]).sum()/years,(l-ref).sum()/years])
df=pd.DataFrame(rows,columns='start etf key cagr fee30 dd vol tail mean peak high longhigh full longfull noeq noeqmean noeqdd wins best omit early late shock10 shock20 offlog totlog'.split())
df.to_csv('exposure.csv',index=False)
pd.DataFrame(episodes,columns='key from to days mean_weight total dd'.split()).to_csv('exposure_off.csv',index=False)
pd.DataFrame(segments,columns='key threshold from to days total dd'.split()).to_csv('exposure_runs.csv',index=False)
pd.DataFrame(annual,columns='key year ret H logdiff'.split()).to_csv('exposure_annual.csv',index=False)
print(len(dates))
print(df.iloc[:len(keys)].drop(columns=['start','etf','shock10','shock20','noeq','tail']).round(4).to_string(index=False))
print(df.query("start==2019").pivot(index='key',columns='etf',values='cagr').round(5))
