"""Once, independent original PDF release legends, bounded first-page extraction."""
from pathlib import Path
import time,hashlib,json,re,datetime as dt,urllib.request,urllib.parse,urllib.error,gzip
from bs4 import BeautifulSoup
import fitz
P=Path('lab55')
records=json.load(open(P/'raw/manifest.json'))
assert not any('HTTPError 403' in str(r) or 'HTTPError 429' in str(r) for r in records)
extra=[];out=[];seen=set();tables=[];T=P/'reasons';T.mkdir()
for r in records:
    if r['role']!='report' or 'path' not in r:continue
    f=Path(r['path']);b=f.read_bytes()
    if f.suffix=='.gz':b=gzip.decompress(b)
    assert hashlib.sha256(b).hexdigest()==r['sha256']
    s=BeautifulSoup(b,'lxml')
    key=r['key']
    candidates={urllib.parse.urljoin(r['url'],a['href']).replace('http://','https://') for a in s.find_all('a',href=True) if re.search(r'(?:data\.txt|chartdata\.htm)$',a['href'],re.I)}
    if len(candidates)==1 and key<'2017Q1':
        url=candidates.pop()
        if not any(a['url'].lower()==url.lower() for a in records):
            z=dict(url=url,key=key,role='legacy');extra.append(z)
            assert urllib.parse.urlparse(url).hostname=='www.federalreserve.gov'
            try:
                time.sleep(.85);z['utc']=dt.datetime.now(dt.timezone.utc).isoformat()
                with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'PQM public research data'}),timeout=14) as h:data=h.read(5000001)
                assert 0<len(data)<5000001
                dest=T/(key+'_chart.gz');dest.write_bytes(gzip.compress(data,mtime=0));z.update(path=str(dest),sha256=hashlib.sha256(data).hexdigest())
            except Exception as e:
                z['error']=repr(e)
                if isinstance(e,urllib.error.HTTPError) and e.code in (401,403,429):break
    if '2005Q1'<=key<='2025Q4':
        table=dict(key=key);tables.append(table)
        old=next((a for a in records if a['role']=='table1' and a['key']==key),None)
        urls={urllib.parse.urljoin(r['url'],a['href']).replace('http://','https://') for a in s.find_all('a',href=True) if ''.join(a.text.lower().split())=='table1' and '.pdf' not in a['href']}
        if old:table.update(old)
        elif len(urls)==1:
            u=urls.pop();table['url']=u;assert urllib.parse.urlparse(u).hostname=='www.federalreserve.gov'
            try:
                time.sleep(.85);table['utc']=dt.datetime.now(dt.timezone.utc).isoformat()
                with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'PQM public research data'}),timeout=14) as h:z=h.read(5000001)
                assert len(z)<5000001 and b'<html' in z.lower()
                dest=T/(key+'.html.gz');dest.write_bytes(gzip.compress(z,mtime=0))
                table.update(path=str(dest),sha256=hashlib.sha256(z).hexdigest())
            except Exception as e:
                table['error']=repr(e)
                if isinstance(e,urllib.error.HTTPError) and e.code in (401,403,429):break
        else:table['error']='no unique link'
    urls={urllib.parse.urljoin(r['url'],a['href']).replace('http://','https://') for a in s.find_all('a',href=True) if re.search(r'(?:fullreport|sloos-\d{6})\.pdf$',a['href'],re.I)}
    row=dict(key=r['key']);out.append(row)
    if len(urls)!=1:row.update(error='missing/ambiguous link',urls=sorted(urls));continue
    url=urls.pop();row['url']=url
    if url in seen:row.update(error='duplicate URL');continue
    seen.add(url);assert urllib.parse.urlparse(url).hostname=='www.federalreserve.gov'
    time.sleep(.85)
    try:
        row['utc']=dt.datetime.now(dt.timezone.utc).isoformat()
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'PQM public research data'}),timeout=14) as h:b=h.read(8000001)
        assert len(b)<=8000000 and b.startswith(b'%PDF')
        with fitz.open(stream=b,filetype='pdf') as doc:
            row.update(sha256=hashlib.sha256(b).hexdigest(),size=len(b),cover=doc[0].get_text()[:3200])
    except Exception as e:
        row['error']=repr(e)
        if isinstance(e,urllib.error.HTTPError) and e.code in (401,403,429):break
    print(r['key'],row.get('error','ok'),flush=True)
(P/'covers.json').write_text(json.dumps(out,indent=1)+'\n')
(T/'manifest.json').write_text(json.dumps(tables,indent=1))
(T/'legacy.json').write_text(json.dumps(extra,indent=1))
