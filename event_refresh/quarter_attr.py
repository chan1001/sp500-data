from quarter import *
panels=[];data=[]
for i in ends[(d[ends].month==12)&(d[ends].year>=2005)&(ends<end)]:
 j=ends.searchsorted(i);a=i+1;b=min(end,ends[j+12]+1)
 x=np.stack([daily_rank(t) for t in ends[j-2:j+1]])
 o=ranks(i)[0]
 weights={'six':dict.fromkeys(o[:6],1)}
 for tag in variants:
  w=selectq(tag,i)[0]
  weights[tag]=w;weights[tag+'eq']=dict.fromkeys(w,1)
 ids=set().union(*weights.values(),o[:6],ranks(ends[j-2])[0][:6])
 vals={}
 for k in ids:
  h=p[a:b+1,k];ok=np.isfinite(h);last=ok.cumprod().sum()
  vals[k]=h[last-1]/h[0]-1 if last else 0.
  l,m,n=x[:,k]
  if max(l,m,n)<32767:
   for label,flag in [('persistent',max(l,m,n)<=6),('new',min(l,m)>6 and n<=6),('faded',l<=6 and 6<n<=20),('accel',l>m>n and n<=6),('other',n<=6 and not(max(l,m,n)<=6 or min(l,m)>6))]:
    if flag:panels.append([d[a].year,names[k],label,l,m,n,vals[k],not ok.all()])
 row={t:sum(vals[k]*v for k,v in w.items())/sum(w.values()) for t,w in weights.items()}
 row['year']=d[a].year
 data.append(row)
q=pd.DataFrame(panels,columns='year ticker group oct nov dec ret gap'.split())
q.to_csv('quarter_groups.csv',index=False)
y=pd.DataFrame(data).set_index('year');y.to_csv('quarter_pure.csv')
print('CAGR',((np.exp(np.log1p(y).mean())-1)*100).round(2))
for k,z in q.groupby('group'):
 print(k,len(z),z.year.nunique(),z.gap.sum(),(100*z.ret.mean()).round(2),(100*z.ret.median()).round(2),z.loc[z.ret.idxmax(),['ticker','year','ret']].values,round(100*z.ret.sort_values().iloc[:-1].mean(),2))
a=q[q.group.isin(['persistent','new'])].pivot_table(index='year',columns='group',values='ret').dropna()
print('paired',len(a),sum(a.persistent>a.new),100*(a.persistent-a.new).mean())
for k in ['N','raw','two','three','mean','blend','accel']:
 diff=np.log1p(y[k])-np.log1p(y.six)
 print(k, (diff>1e-8).sum(),diff.nlargest(2).index.tolist(),round(100*(np.exp(np.log1p(y[k]).drop(diff.nlargest(2).index).mean())-np.exp(np.log1p(y.six).drop(diff.nlargest(2).index).mean())),2))
