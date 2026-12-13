"""Pinned public research files, no SEC calls. Stream CSV and keep redacted columns."""
import datetime,sys,zipfile,gzip,io,csv,hashlib,collections,json,re,urllib.request as u,urllib.error,time
from pathlib import Path
O=Path('lab72/source');O.mkdir(exist_ok=True);tmp=Path(sys.argv[1])
old=json.load(open('lab62/source/manifest.json'));checks=json.load(open('lab62/source/adjacent.json'))
def cik(s):return s.zfill(10) if s.isdigit() and int(s)>0 else ''
ids={cik(r['cik']) for r in csv.DictReader(gzip.open('lab31/results/panel.csv.gz','rt'))}-{''}
m={};stop=False
def get(url,p,limit):
    time.sleep(1)
    with u.urlopen(u.Request(url,headers={'User-Agent':'PQM public academic qualification'}),timeout=90) as h,p.open('wb') as g:
        while b:=h.read(2**20):
            g.write(b);assert g.tell()<=limit
def digest(p,k='sha256'):
    with p.open('rb') as f:return hashlib.file_digest(f,k).hexdigest()
def save():(O/'manifest.json').write_text(json.dumps(m,indent=1)+'\n')
def failed(e,r):
    global stop
    r.update(status='hold',error=type(e).__name__)
    if isinstance(e,urllib.error.HTTPError):
        r['http']=e.code;stop=e.code in (401,403,429)
for key,names in [('SHB2EC',['lbh_blockholders.zip','lbh_proxies.zip']),('WACGV5',['lcf_annual.zip','lcf_quarterly.zip'])]:
    if stop:break
    ref=old[key];p=tmp/(key+'.json')
    r=m[key]=dict(url=ref['source'],utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    try:
        get(r['url'],p,4000000);r.update(sha256=digest(p),prior=ref['sha256'])
        v=json.load(p.open())['data']['latestVersion']
        r.update(version=[v['versionNumber'],v['versionMinorNumber']],license=v['license'],release=v['releaseTime'])
        assert v['versionState']=='RELEASED' and r['license']['name']=='CC BY 4.0' and not v['fileAccessRequest'] and r['version']==ref['version']
        r['status']='released'
    except Exception as e:failed(e,r);save();continue
    save()
    for name in names:
        if stop:break
        p=tmp/name;dest=O/(name[:-4]+'.csv.gz')
        t=m[name]=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),rows=0,projected=0,bad=0,years=collections.Counter(),forms=collections.Counter())
        try:
            f,=[a for a in v['files'] if a['label']==name];d=f['dataFile']
            assert [name,f['restricted'],d['filesize'],d['id'],d['checksum']] in ref['files'] and not f['restricted'] and d['checksum']['type']=='MD5'
            t.update(url='https://dataverse.harvard.edu/api/access/datafile/'+str(d['id']),size=d['filesize'])
            get(t['url'],p,t['size']);t.update(md5=digest(p,'md5'),sha256=digest(p))
            assert p.stat().st_size==t['size'] and t['md5']==d['checksum']['value']
            if name in checks:assert t['sha256']==checks[name]['sha256']
            csv.field_size_limit(8000000)
            with zipfile.ZipFile(p) as z:
                a=max(z.infolist(),key=lambda a:a.file_size);t['members']=[(b.filename,b.CRC,b.file_size) for b in z.infolist()][:12]
                with io.TextIOWrapper(z.open(a),encoding='utf-8-sig',errors='replace',newline='') as g,gzip.GzipFile(str(dest),'wb',compresslevel=5,mtime=0) as out,io.TextIOWrapper(out,encoding='utf8',newline='') as fw:
                    reader=csv.DictReader(g);h=reader.fieldnames;t['columns']=h
                    issuer='subjectCik' if 'subjectCik' in h else 'cik'
                    actor='ownerCik' if 'ownerCik' in h else 'filerCik'
                    w=csv.writer(fw);w.writerow('acc issuer actor form accepted filed changed period group_hash'.split())
                    for b in reader:
                        t['rows']+=1
                        if None in b or None in b.values():t['bad']+=1;continue
                        t['years'][b['filingDate'][:4]]+=1;t['forms'][b['type']]+=1
                        i=cik(b[issuer])
                        if i not in ids:continue
                        note=b.get('groupMembers','').strip()
                        w.writerow([b['accessionNumber'],i,cik(b.get(actor,'')),b['type'],b['acceptanceDatetime'],b['filingDate'],b['dateOfFilingDateChange'],b.get('period',''),hashlib.sha256(note.encode()).hexdigest()[:24] if note else ''])
                        t['projected']+=1
            assert t['projected'] and not t['bad'] and dest.stat().st_size<36000000
            if name in checks:assert checks[name]['rows']==t['rows']
            t.update(status='verified',projection_sha=digest(dest))
        except Exception as e:failed(e,t);dest.unlink(missing_ok=True)
        save();p.unlink(missing_ok=True);print(name,t['status'],t['rows'],t['projected'],flush=True)
