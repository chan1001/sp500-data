"""One bounded Fed pass. Reuse verified prior bytes. Never call SEC or FRED."""
import hashlib,gzip,time,re,json,datetime as dt,urllib.request,urllib.parse,urllib.error,calendar
from pathlib import Path
from bs4 import BeautifulSoup as BS
P=Path('lab55/raw');P.mkdir()
rec=[];cache={};stopped=False
def norm(url):return url.replace('http://','https://').lower()
def sha(b):return hashlib.sha256(b).hexdigest()
for folder in ('lab47/results','lab47/repair'):
    for a in json.load(open(folder+'/summary.json'))['sources']:
        if a.get('status')=='ok':
            f=Path(folder)/'raw'/a['file']
            assert sha(f.read_bytes())==a['sha256']
            cache[norm(a['url'])]=str(f)
def get(url,key,role):
    global stopped
    url=url.replace('http://','https://')
    r=dict(key=key,role=role,url=url);rec.append(r)
    if norm(url) in cache:
        f=Path(cache[norm(url)]);b=f.read_bytes();b=gzip.decompress(b) if f.suffix=='.gz' else b
    else:
        if stopped:r.update(error='access guard');return
        assert urllib.parse.urlparse(url).hostname=='www.federalreserve.gov'
        r['utc']=dt.datetime.now(dt.timezone.utc).isoformat()
        try:
            time.sleep(1.2)
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'PQM public research data'}),timeout=12) as h:
                b=h.read(6000001);r['final']=h.geturl()
            assert 0<len(b)<=6000000 and b'<html' in b.lower()
            f=P/(key+'_'+role+'.html.gz');f.write_bytes(gzip.compress(b,mtime=0))
            cache[norm(url)]=str(f)
        except Exception as e:
            stopped=isinstance(e,urllib.error.HTTPError) and e.code in (401,403,429)
            r.update(error=repr(e));return
    r.update(path=str(f),sha256=sha(b))
    return BS(b,'lxml')
base='https://www.federalreserve.gov/data/sloos.htm'
s=get(base,'sloos','index')
links={}
for h in s.find_all(['h3','h4','h5','h6']):
    y=h.get_text(strip=True)
    if not y.isdigit() or not 1990<=int(y)<=2026:continue
    for a in h.find_next_sibling('div').find_all('a',href=True):
        m=a.get_text(strip=True).strip('*').strip()
        if m not in calendar.month_name[1:]:continue
        mo=list(calendar.month_name).index(m)
        if mo in (3,6,9,12):continue
        k=y+'Q'+str(1+(mo-1)//3)
        if k not in links or mo%3==1:links[k]=urllib.parse.urljoin(base,a['href'])
assert len(links)>=100
for key,url in sorted(links.items(),reverse=True):
    s=get(url,key,'report')
    if not s:continue
    opts={}
    for a in s.find_all('a',href=True):
        t=''.join(a.stripped_strings).lower().replace(' ','')
        if t in ('chartdata','table1') and '.pdf' not in a['href'].lower():
            opts[t]=urllib.parse.urljoin(url,a['href'])
    preferred=['table1','chartdata'] if key=='2017Q4' else ['chartdata','table1']
    for role in preferred:
        if role in opts:
            get(opts[role],key,role);break
    print(key,role,len(rec),flush=True)
for y,slug in [('2021','May-2021-accessible-version'),('2023','2023-may-financial-stability-report-accessibility-tables'),('2025','2025-financial-stability-report-accessibility-tables')]:
    get('https://www.federalreserve.gov/publications/'+slug+'.htm',y,'ebp')
(P/'manifest.json').write_text(json.dumps(rec,indent=1)+'\n')
