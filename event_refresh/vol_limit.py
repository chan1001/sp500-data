from vol_combo import *
def limit(spec):
 tag,m=spec;rows=[]
 for rule in ['21_45','21_40']:
  install(tag,rule);br.overlay=q.overlay;br.pick=q.pick
  for mult in [1,.95,.90,.85,.80]:
   br.scale=np.full(end,mult)
   v,t,*_=br.sim_guard(0,m)
   if mult==1:assert max(abs(v-compare(0,m)[0]))<1e-9
   a=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
   ex=(1+a[~a.index.year.isin([2007,2021])]).prod()**(1/18)-1
   row=[tag,m,rule,mult,*stats(v),ex*100,t/20]
   if m==12:
    for kw in [{'fee':.003},{'gold':False}]:
     row+=list(met(br.sim_guard(0,m,**kw)[0])[:2])
   else:row+=[np.nan]*4
   rows.append(row)
 return rows
if __name__=='__main__':
 with Pool(6) as w:r=w.map(limit,[(tag,m) for m in range(12,0,-1) for tag in ['N','base','D','B']])
 z=pd.DataFrame(sum(r,[]),columns='tag anchor rule mult CAGR MDD early late ex2 worst worst5 ex0721 turn cost30 DD30 nocoin DDcash'.split())
 z.round(5).to_csv('vol_limit.csv',index=False);print(z[(z.anchor==12)&(z.tag=='N')].round(2).to_string(index=False))
