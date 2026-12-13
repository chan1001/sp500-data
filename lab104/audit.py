"""2018Q4/2024Q4. Retrospective QA only. No prices, no returns."""
import requests, pathlib, json, hashlib, zipfile, csv, io, gzip, collections, time
out=pathlib.Path('lab104/out')
out.mkdir(exist_ok=True)
def save(name,x):
 (out/name).write_text(json.dumps(x,indent=1,sort_keys=True))
def get(url,**kw):
 r=requests.get(url,timeout=200,**kw)
 print(url,r.status_code)
 r.raise_for_status()
 return r
def meta(i,url):
 try:
  d=get(url).json()
  save(i+'.json',d)
  return d
 except Exception as e: print(str(e)[:300])
def verify(f):
 name=f['key']
 assert pathlib.Path(name).name==name
 p=pathlib.Path('/tmp')/name
 md=hashlib.md5()
 sh=hashlib.sha256()
 with get(f['links']['self'],stream=True) as r,p.open('wb') as b:
  for block in r.iter_content(1024**2):
   md.update(block)
   sh.update(block)
   b.write(block)
 assert p.stat().st_size==f['size'] and 'md5:'+md.hexdigest()==f['checksum']
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None
  rec=dict(bytes=p.stat().st_size,md5=md.hexdigest(),sha256=sh.hexdigest(),crc32={x.filename:'%08x'%x.CRC for x in z.infolist()})
  save(name+'.json',rec)
  print(rec)
 return p
import struct,zlib,concurrent.futures as cf
def read(i):return json.loads((out/(i+'.json')).read_text())
files={f['key'].split('.')[0]:f for f in read('15783125')['files']}
for row in read('uva')['data']['latestVersion']['files']:
 f=row['dataFile']
 if not row['restricted']:
  files[f['filename'].split('.')[0]]=dict(key=f['filename'],size=f['filesize'],checksum='md5:'+f['md5'],links=dict(self='https://dataverse.lib.virginia.edu/api/access/datafile/'+str(f['id'])))
names='g_application g_patent pg_published_application g_assignee_not_disambiguated pg_assignee_not_disambiguated pg_applicant_not_disambiguated g_us_rel_doc pg_us_rel_doc application patent'.split()
def download(k):
 for delay in [0,15]:
  time.sleep(delay)
  try:
   return verify(files[k])
  except Exception as e:
   print(k,str(e)[:180])
   err=str(e)[:160]
 save(k+'_error',err)
def rows(p):
 with zipfile.ZipFile(p) as z,z.open(next(x for x in z.namelist() if x.endswith('.tsv'))) as raw:
  for line in raw:
   yield line.rstrip(b'\r\n').replace(b'"',b'').split(b'\t')
def inventory():
 import subprocess
 inv={}
 for fn in subprocess.check_output(['git','ls-files'],text=True).splitlines():
  if fn.endswith(('.csv','.csv.gz','.tsv','.tsv.gz')):
   try:
    h=(gzip.open if fn.endswith('.gz') else open)(fn,'rt').readline()[:550]
    if any(t in h.lower() for t in ['name','sector','industry','issuer','sic,','company']):inv[fn]=h
   except Exception:pass
 save('inventory',inv)
inventory()
def extract(k):
 p=futures[k].result()
 if not p:return
 it=rows(p)
 head=next(it)
 print(k,head)
 idx,cols={'patent':(4,[0,1,4]),'g_patent':(2,[0,1,2,4,6]),'pg_published_application':(5,[0,1,2,3,5,6]),'application':(-1,[0,1,2,3,5]),'g_application':(-1,[0,1,3,4])}.get(k,(0,[0,4 if 'applicant' in k else 5] if 'disambiguated' in k else list(range(min(7,len(head))))))
 dest=out/(k+'.tsv.gz')
 bad=n=0
 with gzip.open(dest,'wb',compresslevel=3) as b:
  def emit(row):b.write(b'\t'.join(row[i] for i in cols)+b'\n')
  emit(head)
  for row in it:
   if len(row)!=len(head) and k!='patent':bad+=1;continue
   if len(row)<5 and k=='patent':bad+=1;continue
   if idx>0:
    dt=row[idx]
    if not (b'2018-10-01'<=dt<=b'2018-12-31' or k!='patent' and b'2024-10-01'<=dt<=b'2024-12-31'):
     if k=='pg_published_application' and row[1] in apps:
      prior.write(b'\t'.join([row[0],row[1],dt])+b'\n')
     continue
    ids[k].add(row[0])
   elif idx==-1:
    if row[1] not in ids['g_patent'] and row[1] not in ids['patent']:continue
    if k=='g_application':apps.add(row[0])
   elif row[0] not in ids['pg_published_application' if k.startswith('pg') else 'g_patent']:continue
   emit(row)
   n+=1
 print(k,n,bad)
 save(k+'_parse.json',dict(kept=n,malformed=bad))
ids=collections.defaultdict(set)
apps=set()
with cf.ThreadPoolExecutor(4) as pool,gzip.open(out/'outside.tsv.gz','wb') as prior:
 futures={k:pool.submit(download,k) for k in ['g_patent','g_application','pg_published_application','application','patent']+names[3:8]}
 for k in ['g_patent','g_application','pg_published_application','patent','application']+names[3:8]:
  try:extract(k)
  except Exception as e:print(k,repr(e))
