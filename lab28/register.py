"""Count recorded evaluations, not independent tests."""
import csv,gzip,json,hashlib
from pathlib import Path
import pandas as pd
out=Path('lab28')
a=[];c=[]
for p in sorted(Path('evidence').glob('sl*.json')):
    obj=json.loads(p.read_text())
    r=obj.get('result',obj) if isinstance(obj,dict) else {}
    if not isinstance(r,dict):r={}
    key='';n=0
    for k in ('metrics','results','standalone','rows','summary'):
        v=r.get(k)
        if isinstance(v,list) and v and isinstance(v[0],dict) and any(t in v[0] for t in ['model','factor','equity','fraction','strategy','variant']):
            key=k;n=len(v);break
    a.append([str(p),key,n or None,len(r.get('pairs') or []) if isinstance(r.get('pairs'),list) else None])
pd.DataFrame(a,columns=['source','array','recorded_rows','pair_rows']).to_csv(out/'archive.csv',index=False,float_format='%.0f')
for p in sorted(Path('.').glob('lab*/results/**/nav.csv.gz')):
    with gzip.open(p,'rt') as f:cols=next(csv.reader(f))[1:]
    assert len(set(cols))==len(cols)
    for name in sorted(set(k.rsplit('__',1)[0] for k in cols)):
        sc=[k.rsplit('__',1)[1] for k in cols if k.rsplit('__',1)[0]==name]
        assert set(sc)<={'primary','cost30','unresolved_zero'}
        c.append([str(p.parent),name,len(sc),'primary' in sc,'cost30' in sc,'unresolved_zero' in sc])
x=pd.DataFrame(c,columns=['source','arm','columns','primary','cost30','zero'])
x.to_csv(out/'arms.csv',index=False)
print('archive files, arrays, rows',len(a),sum(bool(i[1]) for i in a),sum(i[2] or 0 for i in a))
print(x.source.nunique(),len(x),x.iloc[:,2:].sum())
