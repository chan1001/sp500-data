import pandas as pd,json,gzip,hashlib,re
from pathlib import Path
from bs4 import BeautifulSoup as BS
D=Path('lab55');o=D/'results';o.mkdir(exist_ok=True)
a=[]
for r in json.load(open(D/'raw/manifest.json')):
    if r['role']!='ebp' or 'path' not in r:continue
    b=gzip.decompress(Path(r['path']).read_bytes());assert hashlib.sha256(b).hexdigest()==r['sha256']
    s=BS(b,'lxml')
    for t in s.find_all('table'):
        rows=[[' '.join(c.text.split()) for c in tr.find_all(['td','th'])] for tr in t.find_all('tr')]
        if not any(len(z)==2 and z[0].lower()=='date' and z[1].lower()=='excess bond premium' for z in rows[:4]):continue
        for z in rows:
            if len(z)!=2:continue
            try:
                t0=pd.to_datetime(z[0],format='%Y%m') if re.fullmatch(r'\d{6}',z[0]) else pd.Timestamp(z[0])
                v=float(z[1].replace('−','-'))
            except ValueError:continue
            a.append(dict(edition=r['key'],month=str(t0.to_period('M')),label=z[0],pp=v))
        break
x=pd.DataFrame(a)
if len(x):
    x.to_csv(o/'ebp.csv',index=False)
    print(x.groupby('edition').month.agg(['min','max','size']))
    z=x.pivot(index='month',columns='edition',values='pp').dropna()
    print(z.loc['2020-06']);z['range_pp']=z.max(axis=1)-z.min(axis=1)
    z['flip']=(z.min(axis=1)<0)&(z.iloc[:,:-1].max(axis=1)>0)
    z.to_csv(o/'ebp_revisions.csv');print(len(z),z.range_pp.median(),z.flip.sum())
