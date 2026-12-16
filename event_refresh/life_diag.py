from lifecycle import *
y=pd.read_csv('life_years.csv',index_col=0)
f=pd.read_csv('life.csv')
out=[]
for name,z in f.groupby('method',sort=False):
 gain=np.log1p(y[name+'_12'])-np.log1p(y.base_12)
 a=f.iloc[:12]
 out.append([name,z.CAGR.mean(),z.CAGR.std(ddof=0),(z.CAGR.values>a.CAGR.values).sum(),z.MDD.mean(),z.early.mean(),z.late.mean(),(gain>1e-6).sum(),(gain< -1e-6).sum(),100*np.expm1(gain.drop(gain.nlargest(1).index).mean()),100*np.expm1(gain.drop(gain.nlargest(2).index).mean())])
t=pd.DataFrame(out,columns='method mean sd wins avgDD early late yearWin loss omit1 omit2'.split())
print(t.round(2).to_string(index=False));t.to_csv('life_diag.csv',index=False)
for ix,row in y.iterrows():
 i=np.where((d.year==int(ix[:4])-1)&year)[0][0]
 a,b=[Counter(select(tag,i)[0]) for tag in ['base','repeat']]
 if a!=b:print(ix[:4],round(row.base_12*100,2),round(row.repeat_12*100,2),[names[k] for k in a-b], [names[k] for k in b-a])
z=pd.read_csv('life_forward.csv');u=z[z.horizon==12].pivot(index='date',columns='label',values='gain');a=(u['repeat']-u.new).dropna()*100
print('paired',u.loc[a.index,['repeat','new']].mean()*100)
print('reentry',a.reindex(z[z.state=='return'].date.unique()).round(2))
print('year means',a.groupby(a.index.str[:4]).mean().round(1))
