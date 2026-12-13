"""No-return falsification controls and cross-source accounting availability."""
from audit import *
s=pd.DataFrame({'acc':['x','x','y','y'],'url':['a','b','a','b']})
t=pd.DataFrame({'acc':['x']*4+['y']*2,'url':['a','a','b','b','a','b'],'line':[1,2,1,2,1,1],'price':[12,12,12,12,8,9]})
a,b=mirrored(t,['line','price'],s)
assert b=={'y'} and len(a[a.acc=='x'])==2
assert mirrored(t.iloc[1:],['line','price'],s)[1]=={'x','y'}
assert mirrored(t[t.url=='a'],['line','price'],s)[1]=={'x','y'}
assert role(pd.Series(['false','0','TRUE','1','2',''])).isna().tolist()==[False]*4+[True]*2
ts=clock(pd.Series(['20181001200102','2024-12-31 16:03:00','20180230120000','']))
assert ts.iloc[0]==pd.Timestamp('2018-10-01 20:01:02') and ts.iloc[1].hour==16 and ts.isna().sum()==2
assert cik(pd.Series(['00001','0','','456.0','x'])).tolist()==['0000000001','','','0000000456','']
x=pd.read_csv('lab32/panel.csv',dtype={'cik':str});x=x[x.date.isin(['2018-12-31','2024-12-31'])].copy()
x['year']=x.date.str[:4].astype(int)
x['repurchase_state']=np.select([x.buy.isna(),x.buy.eq(0),x.buy.gt(0)],['missing','explicit_zero','positive'],default='other')
x['contemporaneous_quarter']=(date(x.end).dt.to_period('Q')==date(x.date).dt.to_period('Q'))&(date(x.filed)<date(x.date))
x[['year','ticker','cik','sample','filed','end','accn','id_pair','repurchase_state','contemporaneous_quarter','common3_linked','market_cap_admitted']].to_csv(O/'buyback_gate.csv',index=False)
print(pd.crosstab(x.year,x.repurchase_state),x.contemporaneous_quarter.sum())
print('synthetic multiplicity, missing mirror, conflict, role, time, CIK controls passed')
