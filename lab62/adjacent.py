"""SLX61 independent source qualification. Author and license in SOURCES.md."""
from pathlib import Path
import csv,io,hashlib,datetime,sys,zipfile,collections,urllib.request as u,urllib.error as e,json,re,time
M=json.load(open('lab62/source/manifest.json'));tmp=Path(sys.argv[1]);out={};stop=False
for key,name in [('TZM1QT','lhr_header.zip'),('TZM1QT','lhr_submission.zip'),('SHB2EC','lbh_blockholders.zip'),('SHB2EC','lbh_proxies.zip'),('WACGV5','lcf_annual.zip')]:
    if stop:break
    v=M[key];f,=[a for a in v['files'] if a[0]==name]
    assert v['license']['name']=='CC BY 4.0' and f[1] is False and f[2]<190000000 and f[4]['type']=='MD5'
    url='https://dataverse.harvard.edu/api/access/datafile/'+str(f[3]);p=tmp/name
    r=out[name]=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),doi='10.7910/DVN/'+key,url=url)
    try:
        time.sleep(1)
        with u.urlopen(u.Request(url,headers={'User-Agent':'PQM public data qualification'}),timeout=75) as h,p.open('wb') as g:
            while b:=h.read(2**20):
                g.write(b);assert g.tell()<=f[2]
        with p.open('rb') as b:r['md5']=hashlib.file_digest(b,'md5').hexdigest()
        with p.open('rb') as b:r['sha256']=hashlib.file_digest(b,'sha256').hexdigest()
        assert p.stat().st_size==f[2] and r['md5']==f[4]['value']
        csv.field_size_limit(2000000)
        with zipfile.ZipFile(p) as z:
            a=max(z.infolist(),key=lambda a:a.file_size);assert a.file_size<5000000000
            r['member']=a.filename
            with io.TextIOWrapper(z.open(a),encoding='utf-8-sig',errors='replace',newline='') as g:
                reader=csv.reader(g);cols=next(reader);assert len(cols)>1 and all(re.fullmatch('[a-zA-Z0-9_. -]{0,100}',s) for s in cols)
                r['columns']=cols
                idx={s.lower():i for i,s in enumerate(cols)}
                select={s:i for s,i in idx.items() if s in ['accessionnumber','filingdate','acceptancedatetime','period','periodofreport','documenttype','type','filerciK'.lower(),'issuercik','subjectcik','reportcalendarorquarter','amendmenttype','dateoffilingdatechange']}
                fill=collections.Counter();years=collections.Counter();forms=collections.Counter();r.update(rows=0,bad=0)
                for row in reader:
                    r['rows']+=1
                    if len(row)!=len(cols):r['bad']+=1;continue
                    for s,i in select.items():
                        if row[i].strip():fill[s]+=1
                    if 'filingdate' in idx:
                        d=row[idx['filingdate']][:4]
                        if d.isdigit():years[d]+=1
                    if 'type' in idx:
                        t=row[idx['type']]
                        if re.fullmatch('[A-Z0-9 /.-]{1,20}',t):forms[t]+=1
                r.update(nonempty=fill,years=years,forms=forms.most_common(20),status='crc_ok')
    except Exception as ex:
        r.update(status='error',error=type(ex).__name__)
        if isinstance(ex,e.HTTPError):r['http']=ex.code;stop=ex.code in (401,403,429)
    p.unlink(missing_ok=True)
    Path('lab62/source/adjacent.json').write_text(json.dumps(out,indent=1)+'\n')
