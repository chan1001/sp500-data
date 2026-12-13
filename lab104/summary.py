import csv, gzip, re, pathlib, json, collections, math, hashlib
from pathlib import Path
from collections import Counter, defaultdict
out=Path('lab104/results')
out.mkdir(exist_ok=True)
D=Path('lab104/out')
def save(name,x):
 (out/name).write_text(json.dumps(x,indent=1,sort_keys=True))
import requests
def read(k):return json.load(open(D/(k+'.json')))
def get(url):
 r=requests.get(url,timeout=90)
 print(url,r.status_code)
 if not r.ok:print(r.text[:250])
 r.raise_for_status()
 return r
def fda():
 for y in ['2018','2024']:
  for typ in ['drug','device','food']:
   k=typ+y
   try:
    n=read(k)['meta']['results']['total']
    a=[]
    for start in range(0,n,500):
     d=get(f'https://api.fda.gov/{typ}/enforcement.json?search=report_date:[{y}1001+TO+{y}1231]&limit=500&skip={start}').json()
     assert d['meta']['results']['total']==n
     a.extend(d['results'])
    assert len(a)==n==len(set(r['recall_number'] for r in a))
    with gzip.open(out/(k+'.csv.gz'),'wt') as b:
     w=csv.DictWriter(b,fieldnames='event_id recall_number report_date recall_initiation_date classification recalling_firm reason_for_recall'.split(),extrasaction='ignore')
     w.writeheader()
     w.writerows(a)
    save(k+'_summary',dict(records=n,events=len(set(r['event_id'] for r in a)),firms=len(set(r['recalling_firm'] for r in a))))
   except Exception as e: print(k,repr(e)[:150])
fda()
