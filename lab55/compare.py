"""Keep reconstructed history and as-reported values in separate columns."""
import json,pandas as pd,numpy as np
from pathlib import Path
O=Path('lab55/results')
x=pd.read_csv(O/'quarters.csv',index_col=0)
q=json.load(open('lab47/verified_q4.json'))['rows']
for row in q:
    t=str(row['survey_year'])+'Q4'
    assert x.at[t,'tight']==row['tight'] and x.at[t,'demand']==row['demand'],(t,row)
a=pd.read_csv(O/'vintages.csv.gz')
assert (a.edition>=a.obs).all() and not a.duplicated(['edition','obs']).any()
v=a.groupby('obs')
c=x[['status','bound','tight','demand']].join(v.edition.agg(['min','max','size']))
for k in ['tight','demand','spread']:
    c[k+'_first_archived']=v[k].first()
    c[k+'_last_archived']=v[k].last()
    c[k+'_range']=v[k].max()-v[k].min()
    c[k+'_state_change']=(((v[k].min()<0)&(v[k].max()>=0)) if k=='demand' else ((v[k].min()<=0)&(v[k].max()>0))).where(v[k].count()>1)
c.to_csv(O/'revisions.csv')
print('15 Q4 matched',len(a),a.edition.nunique(),a.obs.nunique())
print(c[['tight_range','demand_range']].describe())
for k in ('tight','demand','spread'):
 print(k,(c[k+'_range']>.00001).sum(),c[k+'_state_change'].sum())
j=json.load(open('lab48/results.json'))['reserve']
for key,z in j.items():
    w=pd.DataFrame(z['annual'])
    for b in ['matched','gold','cash','bond']:
        test=np.log1p(w.dynamic)-np.log1p(w[b])
        assert abs(test.mean()-z['pairs']['full'][b]['mean'])<1e-10
    print(key,len(w),'SLX48 pair parity')
audit=pd.read_csv(O/'checks.csv',index_col=0)
assert (audit[['tight_delta','demand_delta']].abs()<=.100001).all().all()
assert (audit.tight.gt(0)==x.loc[audit.index,'tight'].gt(0)).all()
assert (audit.demand.lt(0)==x.loc[audit.index,'demand'].lt(0)).all()
main=x.loc['2009Q4':'2024Q3']
assert len(main)==60 and main.pdf_release.notna().all() and (main.bound>=main.pdf_release).all()
assert (main.status=='paired').all()
