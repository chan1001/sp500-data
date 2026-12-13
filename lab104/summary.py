import csv, gzip, re, pathlib, json, collections, math, hashlib
from pathlib import Path
from collections import Counter, defaultdict
out=Path('lab104/results')
out.mkdir(exist_ok=True)
D=Path('lab104/out')
def save(name,x):
 (out/name).write_text(json.dumps(x,indent=1,sort_keys=True))
import requests,zipfile,io
m=json.load(open('lab62/source/manifest.json'))['header']
p=Path('/tmp/lit.zip')
with requests.get(m['source'],stream=True,timeout=180) as r,p.open('wb') as b:
 r.raise_for_status()
 for block in r.iter_content(1024**2):b.write(block)
assert p.stat().st_size==m['bytes']
for alg in ['sha256','md5']:
 with p.open('rb') as b:assert hashlib.file_digest(b,alg).hexdigest()==m[alg]
ids={(r['year'],str(int(r['cik']))) for r in csv.DictReader(open('lab62/results/identity.csv')) if r['proxy']=='True'}
a={'2018':{},'2024':{}}
csv.field_size_limit(10000000)
with zipfile.ZipFile(p) as z,z.open('lit_header.csv') as stream:
 it=csv.reader(io.TextIOWrapper(stream,encoding='utf-8-sig',errors='replace'))
 h=next(it)
 print(h[:5])
 ix=[h.index(t) for t in ['filingDate','issuerCik','issuerName','issuerSic','accessionNumber']]
 sample=0
 for row in it:
  if len(row)!=len(h):continue
  dt=row[ix[0]].replace('-','')[:8]
  if sample<2:print(dt,row[ix[1]]);sample+=1
  y=dt[:4]
  if y not in a or not y+'0101'<=dt<y+'1001':continue
  cik=row[ix[1]].split('.')[0].lstrip('0')
  if (y,cik) not in ids or not row[ix[2]]:continue
  a[y][cik]=max(a[y].get(cik,[]),[dt,row[ix[2]],row[ix[3]],row[ix[4]]])
for y in a:
 print(y,len(a[y]),list(a[y].items())[:2])
 save(y+'.json',dict(url=m['source'],sha256=m['sha256'],data=a[y]))
