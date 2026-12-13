"""Bounded independent academic source intake. No PII or signed URLs in logs."""
from pathlib import Path
import hashlib,urllib.request as u,urllib.error as e,sys,datetime,json,time,zipfile,csv,io,re
O=Path('lab62/source');O.mkdir(exist_ok=True);D=Path(sys.argv[1]);D.mkdir(exist_ok=True)
src=Path('lab56/results')
assert hashlib.sha256((src/'metadata.json').read_bytes()).hexdigest()=='a32f7eaef6df4fcfe2b34a53de4b968f5a4fe4fdc4250cc88b717be76ec0ad60'
v=json.loads((src/'metadata.json').read_bytes())['data']['latestVersion']
assert v['versionNumber']==430 and v['versionMinorNumber']==0 and v['license']['name']=='CC BY 4.0' and not v['fileAccessRequest']
m={};stop=False
def checkpoint():
    (O/'manifest.json').write_text(json.dumps(m,indent=1)+'\n')
def request(key,url,p,limit):
    global stop
    r=m[key]=dict(source=url,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),status='guard_stop' if stop else 'started')
    checkpoint()
    if stop:return
    try:
        time.sleep(1)
        md=hashlib.md5();sh=hashlib.sha256();n=0
        with u.urlopen(u.Request(url,headers={'User-Agent':'PQM academic data qualification'}),timeout=95) as h,p.open('wb') as f:
            r['http']=h.status
            while b:=h.read(2**20):
                n+=len(b);assert n<=limit
                md.update(b);sh.update(b);f.write(b)
        r.update(bytes=n,md5=md.hexdigest(),sha256=sh.hexdigest(),status='received')
    except Exception as ex:
        r.update(status='error',error=type(ex).__name__)
        if isinstance(ex,e.HTTPError):
            r['http']=ex.code;stop=ex.code in (401,403,429)
    checkpoint()
    return r if r['status']=='received' else None
for k in ['header','submission','reportingowner','nonderiv','footnotes']:
    name='lit_'+k+'.zip';p=D/name
    x,=[a for a in v['files'] if a['label']==name]
    f=x['dataFile'];assert not x['restricted'] and f['checksum']['type']=='MD5'
    r=request(k,'https://dataverse.harvard.edu/api/access/datafile/'+str(f['id']),p,f['filesize'])
    if r:
        try:
            assert r['md5']==f['checksum']['value'] and r['bytes']==f['filesize']
            with zipfile.ZipFile(p) as z:
                r['members']=[(a.filename,a.file_size,a.CRC) for a in z.infolist()][:20]
                a=max(z.infolist(),key=lambda a:a.file_size)
                assert a.file_size<50_000_000_000
                with z.open(a) as g:
                    head=g.readline(16384).decode('utf-8-sig').strip()
                    sep=max([',','|','\t',';'],key=head.count)
                    cols=next(csv.reader([head],delimiter=sep))
                    assert len(cols)>1 and all(re.fullmatch('[a-zA-Z0-9_. -]{0,100}',s) for s in cols)
                    r.update(columns=cols,sep=sep,member=a.filename,status='verified')
        except Exception as ex:r.update(status='quarantine',error=type(ex).__name__)
        checkpoint()
    print(k,m[k]['status'],flush=True)
for key in ['TZM1QT','SHB2EC','WACGV5']:
    p=D/(key+'.json')
    r=request(key,'https://dataverse.harvard.edu/api/datasets/:persistentId/?persistentId=doi:10.7910/DVN/'+key,p,8000000)
    if r:
        try:
            vv=json.loads(p.read_bytes())['data']['latestVersion']
            assert vv['versionState']=='RELEASED'
            r.update(status='metadata',version=[vv['versionNumber'],vv['versionMinorNumber']],release=vv['releaseTime'],license=vv.get('license'),files=[(a['label'],a['restricted'],a['dataFile']['filesize'],a['dataFile']['id'],a['dataFile'].get('checksum')) for a in vv['files']])
        except Exception as ex:r.update(status='metadata_error',error=type(ex).__name__)
        checkpoint()
print('verified',sum(r['status']=='verified' for r in m.values()))
