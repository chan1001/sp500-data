"""One initial archival pass. Offline processing never invokes this."""
import csv,gzip,json,hashlib,time,urllib.error,datetime
from pathlib import Path
from pqm_signal_lab_slx09b import get
p=Path('lab32/raw');p.mkdir(exist_ok=False)
rows=[];stop=False
for cik in sorted({x['cik'] for x in csv.DictReader(open('lab32/sample.csv'))}):
    url='https://data.sec.gov/api/xbrl/companyfacts/CIK'+cik+'.json'
    r=dict(cik=cik,url=url,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),status='guard')
    rows.append(r)
    if stop:continue
    try:
        data=get(url)
        assert len(data)<100000001 and int(json.loads(data)['cik'])==int(cik)
        b=gzip.compress(data,compresslevel=5,mtime=0)
        (p/(cik+'.json.gz')).write_bytes(b)
        r.update(status='ok',size=len(data),sha256=hashlib.sha256(data).hexdigest(),gzip_sha256=hashlib.sha256(b).hexdigest())
    except urllib.error.HTTPError as e:
        stop=e.code in (403,429);r.update(status='http',error=str(e))
    except Exception as e:r.update(status='failure',error=repr(e))
    print(cik,r['status'],flush=True)
    time.sleep(2)
(p/'manifest.json').write_text(json.dumps(rows,indent=2)+'\n')
