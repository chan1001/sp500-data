"""2018Q4/2024Q4. Retrospective QA only. No prices, no returns."""
import requests, pathlib, json, hashlib, zipfile, csv, io, gzip, collections, time
out=pathlib.Path('lab104/out')
out.mkdir(exist_ok=True)
def save(name,x):
 (out/name).write_text(json.dumps(x,indent=1,sort_keys=True))
def get(url,**kw):
 r=requests.get(url,timeout=90,**kw)
 print(url,r.status_code)
 r.raise_for_status()
 return r
def meta(i,url):
 try:
  d=get(url).json()
  save(i+'.json',d)
  return d
 except Exception as e: print(str(e)[:300])
def run():
 ds={}
 for i in ['15783125','15058362']:
  d=meta(i,'https://zenodo.org/api/records/'+i)
  if d:
   ds[i]=d['files']
   print(i,[f['key'] for f in ds[i]])
 u=meta('uva','https://dataverse.lib.virginia.edu/api/datasets/:persistentId/?persistentId=doi:10.18130/V3/YOTFLM')
 if u: print([f['label'] for f in u['data']['latestVersion']['files']][:90])
 for q in ['2018','2024']:
  for typ in ['drug','device','food']:
   meta(typ+q,f'https://api.fda.gov/{typ}/enforcement.json?search=report_date:[{q}1001+TO+{q}1231]&limit=1')
run()
