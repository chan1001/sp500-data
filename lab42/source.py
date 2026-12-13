from pathlib import Path
import urllib.request,hashlib,json,datetime
p=Path('lab42/external');p.mkdir()
records={}
for file,url in [('TFF2024.zip','https://www.cftc.gov/files/dea/history/fut_fin_txt_2024.zip')]+[(k+'.csv','https://fred.stlouisfed.org/graph/fredgraph.csv?id='+k) for k in ('BAA10Y','T10Y3M')]:
 r=dict(url=url,utc=datetime.datetime.now(datetime.timezone.utc).isoformat());records[file]=r
 try:
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'PQM public research data'}),timeout=25) as f:b=f.read(15000001)
  assert 0<len(b)<=15000000 and (b.startswith(b'PK') if file.endswith('zip') else file[:-4].encode() in b[:150])
  (p/file).write_bytes(b);r.update(size=len(b),sha256=hashlib.sha256(b).hexdigest())
 except Exception as e:r['error']=repr(e)
(p/'status.json').write_text(json.dumps(records,indent=2)+'\n')
