import csv, gzip, re, pathlib, json, collections, math, hashlib
from pathlib import Path
from collections import Counter, defaultdict
out=Path('lab104/results')
out.mkdir(exist_ok=True)
D=Path('lab104/out')
def save(name,x):
 (out/name).write_text(json.dumps(x,indent=1,sort_keys=True))
import requests
for y in ['2018','2024']:
 url='https://api.github.com/repos/datasets/s-and-p-500-companies/commits'
 r=requests.get(url,params=dict(path='data/constituents.csv',until=y+'-09-30T23:59:59Z',per_page=1),timeout=45)
 print(r.status_code)
 if not r.ok or not r.json():continue
 t=r.json()[0]
 link='https://raw.githubusercontent.com/datasets/s-and-p-500-companies/'+t['sha']+'/data/constituents.csv'
 raw=requests.get(link,timeout=45)
 raw.raise_for_status()
 dt=t['commit']['committer']['date']
 rows=list(csv.DictReader(raw.content.decode('utf-8-sig').splitlines()))
 print(dt,rows[:1])
 ids=[r for r in csv.DictReader(open('lab62/results/identity.csv')) if r['proxy']=='True' and r['year']==y]
 a={}
 for r in ids:
  c=str(int(r['cik']))
  pool=[v for v in rows if v['Symbol']==r['ticker'] and (not v.get('CIK') or str(int(v['CIK']))==c)]
  if len(pool)!=1:continue
  v=pool[0]
  a[c]=[dt,v.get('Security') or v.get('Name'),v.get('GICS Sector') or v.get('Sector'),t['sha']]
 print(len(a))
 save(y+'.json',dict(url=link,sha256=hashlib.sha256(raw.content).hexdigest(),data=a))
