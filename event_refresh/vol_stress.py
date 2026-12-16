from vol_study import *
def probe(spec):
 tag,k=spec;rows=[]
 for name,kw in [('regular',{}),('30bp',dict(fee=.003)),('cash',dict(gold=False)),('cash25',dict(gold=False,first=np.where(year&(d.year==2000))[0][0]))]:
  install(tag,k);v,t,*_=compare(0,12,**kw)
  first=kw.get('first',start);yr=pd.Series(v,index=d[first:]).resample('YE').last().pct_change().dropna()
  def rate(z):return 100*((1+z).prod()**(1/len(z))-1)
  rows.append([tag,k,name,rate(yr),100*(min(v/np.maximum.accumulate(v))-1),rate(yr[yr.index.year!=2021]),rate(yr.iloc[:5]),rate(yr.iloc[-5:])])
 return rows
if __name__=='__main__':
 with Pool(6) as w:r=w.map(probe,[(t,k) for t in ['base','N','B','D'] for k in ['21_45','21_40','steps','two','fast','stepback','target']])
 pd.DataFrame(sum(r,[]),columns='tag rule test CAGR MDD ex21 first5 last5'.split()).round(5).to_csv('vol_stress.csv',index=False)
