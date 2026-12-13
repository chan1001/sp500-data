import csv, gzip, re, pathlib, json, collections, math, hashlib
from pathlib import Path
from collections import Counter, defaultdict
out=Path('lab104/results')
out.mkdir(exist_ok=True)
D=Path('lab104/out')
def save(name,x):
 (out/name).write_text(json.dumps(x,indent=1,sort_keys=True))
import requests,zipfile,io
for y in ['2018','2024']:
 ids={int(r['cik']) for r in csv.DictReader(open('lab62/results/identity.csv')) if r['year']==y and r['proxy']=='True'}
 for url in [f'https://www.sec.gov/files/dera/data/financial-statement-data-sets/{y}q3.zip',f'https://www.sec.gov/Archives/edgar/full-index/{y}/QTR3/master.idx']:
  try:
   r=requests.get(url,headers={'User-Agent':'PQM research chan1001 https://github.com/chan1001/sp500-data'},timeout=75)
   print(url,r.status_code)
   if r.status_code in [403,429]:break
   r.raise_for_status()
   a={}
   if url.endswith('zip'):
    z=zipfile.ZipFile(io.BytesIO(r.content))
    assert z.testzip() is None
    for t in csv.DictReader(io.TextIOWrapper(z.open('sub.txt'),encoding='utf-8'),delimiter='\t',quoting=csv.QUOTE_NONE):
     if int(t['cik']) in ids and t['filed']<y+'1001':
      a.setdefault(str(int(t['cik'])),[]).append([t['filed'],t['name'],t['sic'],t['adsh']])
   else:
    for line in r.content.decode('latin1').splitlines():
     t=line.split('|')
     if len(t)==5 and t[0].isdigit() and int(t[0]) in ids:
      a.setdefault(str(int(t[0])),[]).append([t[3],t[1],'',t[4]])
   save(y+'.json',dict(url=url,sha256=hashlib.sha256(r.content).hexdigest(),data={k:max(v) for k,v in a.items()}))
   print(len(a))
   break
  except Exception as e:print(repr(e))
