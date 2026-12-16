from selective import *
def study(pair):
 tag,kind=pair;switch(basepick if tag=='base' else neutral)
 f=special(kind);q.flags=f
 v,t,tr,*_=compare(0,12)
 a=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
 row=[tag,kind,*stats(v),*describe(f),met(compare(0,12,fee=.003)[0])[0],met(compare(0,12,gold=False)[0])[0]]
 return row,a
if __name__=='__main__':
 specs=[(tag,k) for tag in ['N','base'] for k in ['hold']+['R%d_%d'%(n,j) for n in [10,15,20,25,40,60] for j in [2,3,4,5]]]
 with Pool(6) as w:r=w.map(study,specs)
 z=pd.DataFrame([row for row,a in r],columns='tag kind CAGR MDD early late ex2 worst worst5 entry exit stop20 back20 active fee30 noGold'.split())
 z.round(5).to_csv('response_check.csv',index=False)
 a=pd.DataFrame({row[0]+row[1]:v for row,v in r});a.to_csv('response_check_year.csv')
 for tag in ['N','base']:
  print(z[z.tag==tag].set_index('kind').CAGR.to_dict())
  for k in ['R20_3','R60_3']:
   g=np.log1p(a[tag+k])-np.log1p(a[tag+'hold']);print(tag,k,(g[g.abs()>1e-5]*100).round(3));print('omit2',np.expm1(g.drop(g.nlargest(2).index).mean())*100)
