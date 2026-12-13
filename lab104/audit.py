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
def probe(k):
 try:
  with get(files[k]['links']['self'],stream=True) as r:
   b=next(r.iter_content(32768))
   assert b[:4]==b'PK\x03\x04'
   off=30+sum(struct.unpack('<HH',b[26:30]))
   line=zlib.decompressobj(-15).decompress(b[off:]).splitlines()[0]
   return line.decode('utf8')[:700]
 except Exception as e:return str(e)[:150]
with cf.ThreadPoolExecutor(3) as pool:
 save('headers',dict(zip(names,pool.map(probe,names))))
verify(files['g_application'])
