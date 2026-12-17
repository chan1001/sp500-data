"""Optional public FINRA TRF activity witness. A positive partial print is not consolidated volume."""
import argparse, time, re, hashlib, subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Event
import pandas as pd, duckdb
URL='https://cdn.finra.org/equity/regsho/daily/'
def validate(data,ymd):
    if len(data)>3000000 or not data.startswith(b'Date|Symbol|ShortVolume|'):raise ValueError('header')
    lines=data.decode('ascii').strip().splitlines()
    fields=lines[0].split('|')
    assert 'TotalVolume' in fields and fields[1]=='Symbol'
    assert int(lines[-1])==len(lines)-2>=1000
    i=fields.index('TotalVolume')
    values={}
    for line in lines[1:-1]:
        r=line.split('|')
        if len(r)!=len(fields) or r[0]!=ymd or r[1] in values:raise ValueError('duplicate or bad record')
        values[r[1]]=int(r[i])
    return values
def run(screen,dst,out,download=False):
    dst.mkdir(exist_ok=True)
    with duckdb.connect() as db:
        db.read_parquet(str(screen)).create_view('q')
        groups=db.sql("""select strftime(date,'%Y%m%d') ymd,list(ticker order by ticker) tickers from q
         where price_pass and volume is null and date>='2009-08-03' group by 1 order by 1""").fetchall()
    stop=Event()
    def check(g):
        d,ns=g
        name=('FNYXshvol' if d=='20101122' else 'FNSQshvol')+d+'.txt'
        p=dst/name
        try:
            if not p.is_file():
                if not download or stop.is_set():return None
                r=subprocess.run(['curl','--silent','--show-error','--max-time','25','--max-filesize','3000000','--write-out','%{http_code}',URL+name],capture_output=True,timeout=32)
                code=r.stdout[-3:]
                if code==b'429':stop.set()
                if r.returncode or code!=b'200':
                    print(d,code,flush=True)
                    return None
                data=r.stdout[:-3]
                values=validate(data,d)
                p.write_bytes(data)
            else:data=p.read_bytes();values=validate(data,d)
            day=d[:4]+'-'+d[4:6]+'-'+d[6:]
            sha=hashlib.sha256(data).hexdigest()
            # Frozen issue labels have a YYYYMM suffix. No extrapolation through symbol changes.
            rows=[]
            for n in ns:
                symbol=re.sub('-[0-9]{6}$','',n)
                if n=='EKDKQ-201309' and day<'2012-01-19':symbol='EK'
                if n=='HSH-201408' and day=='2011-10-27':symbol='SLE'
                rows.append([day,n,symbol,values.get(symbol,0)>0])
            return [day,name,sha],rows
        except Exception as exc:print(d,repr(exc)[:80],flush=True)
    def items():
        for g in sorted(groups,key=lambda g:-len(g[1])):
            if download and not stop.is_set() and not (dst/('FNSQshvol'+g[0]+'.txt')).exists():time.sleep(.45)
            yield g
    with ThreadPoolExecutor(max_workers=5) as pool:
        jobs=[]
        for i,g in enumerate(items()):
            jobs.append(pool.submit(check,g))
            if i%200==0:print('progress',i,len(groups),flush=True)
        good=[j.result() for j in jobs if j.result()]
    if len(good)!=len(groups):raise ValueError('incomplete set of sessions')
    q=pd.DataFrame([a for a,b in good],columns='date file sha256'.split()).sort_values('date')
    v=pd.DataFrame([r for _,b in good for r in b],columns='date ticker symbol positive_print'.split()).sort_values(['date','ticker'])
    print('FINRA',len(groups),len(q),len(v),v.positive_print.sum())
    assert len(q)==1786 and len(v)==17642 and v.positive_print.all()
    saved=Path(__file__).resolve().parent/'evidence'/'trf_manifest.csv'
    if saved.exists():pd.testing.assert_frame_equal(q.reset_index(drop=True),pd.read_csv(saved))
    out.mkdir(exist_ok=True)
    q.to_csv(out/'trf_manifest.csv',index=False)
    v.to_csv(out/'trf_prints.csv',index=False)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('screen','cache','out'):p.add_argument(k,type=Path)
    p.add_argument('--download',action='store_true')
    a=p.parse_args()
    run(a.screen,a.cache,a.out,a.download)
