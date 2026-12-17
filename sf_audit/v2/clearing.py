"""Retrospective NSCC previous-close comparison. No FTD quantity is treated as volume.
A reference can be stale, estimated or on a different basis. Never used for a trade.
"""
from pathlib import Path
import sys,zipfile,re,hashlib,duckdb,pandas as pd
V=Path(__file__).resolve().parent
E=V/'evidence'
sys.path.insert(0,str(V.parent))
from panel import FRESH,digest
def symbol(t):
    x=t.ticker.split('-')[0]
    if x=='JAVA' and t.day<'20070827':return 'SUNW'
    return dict(ABKFQ='ABK',EKDKQ='EK',MTLQQ='GM',WAMUQ='WM',LEHMQ='LEH',
       CCTYQ='CC',CITGQ='CIT',H='RLG',HSH='SLE').get(x,x)
def targets(screen,raw):
    assert digest(raw)==FRESH
    with duckdb.connect() as c:
        c.read_parquet(str(screen)).create_view('p')
        c.read_parquet(str(raw)).create_view('r')
        x=c.sql("""with cal as (select date,lead(date) over(order by date) as next_day
            from r where ticker='SPY' and date>='2007-04-05'),
            sample as (select ticker,date,close from p where volume is null and price_pass
              union all select ticker,date,close from r where ticker='SPY')
            select ticker,strftime(date,'%Y-%m-%d') as date,close,strftime(next_day,'%Y%m%d') as day
            from sample join cal using(date) where date between '2007-04-05' and '2016-09-02'
            order by date,ticker""").df()
    x['sym']=[symbol(t) for t in x.itertuples()]
    assert not x.duplicated(['day','sym']).any()
    return x
def extract(directory,manifest,syms):
    rows=[];meta=[]
    syms={n.encode() for n in syms}
    for file in manifest.itertuples():
        path=directory/file.url.split('/')[-1]
        if digest(path)!=file.sha256:raise ValueError(path)
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if not name.lower().endswith('.txt'):continue
                if z.getinfo(name).file_size>50000000:raise ValueError(name)
                data=z.read(name)
                if not data.startswith(b'SETTLEMENT DATE|CUSIP|SYMBOL|'):raise ValueError(name)
                dates=set();count=0
                for line in data.splitlines():
                    if len(line)<8 or not line[:8].isdigit():continue
                    count+=1
                    dates.add(line[:8])
                    a=line.split(b'|')
                    if len(a)<6 or a[2] not in syms or a[-1].strip() in {b'.',b'',b'0',b'0.00'}:continue
                    v=float(a[-1])
                    if v<=0:continue
                    rows.append([a[0].decode(),a[2].decode(),hashlib.sha256(a[1]).hexdigest()[:16],
                        a[4].decode('latin1'),v])
                m=re.search(b'Trailer record count +([0-9]+)',data)
                if m and int(m[1])!=count:raise ValueError((name,count,int(m[1])))
                meta.append([name,min(dates).decode(),max(dates).decode(),len(dates),count, bool(m)])
    y=pd.DataFrame(rows,columns='day sym id_hash description reference'.split())
    m=pd.DataFrame(meta,columns='file first_date last_date sessions records trailer_checked'.split())
    return y,m
def link(directory,screen,raw,manifest):
    x=targets(screen,raw)
    y,m=extract(directory,manifest,set(x.sym))
    u=x.merge(y,on=['day','sym'],validate='one_to_many')
    u['gap_bp']=10000*(u.reference/u.close-1)
    u['within_half_cent']=(u.reference-u.close).abs()<=.005001
    u['settlement']=pd.to_datetime(u.day,format='%Y%m%d').dt.strftime('%Y-%m-%d')
    assert (u.settlement>u.date).all()
    return x,u,m
def run(directory,screen,raw,out):
    man=pd.read_csv(V/'clearing_manifest.csv')
    assert man.url.is_unique and len(man)==182
    x,u,m=link(directory,screen,raw,man)
    whitelist=pd.read_csv(V/'clearing_ids.csv',dtype=str)
    u=u.merge(whitelist[['ticker','sym','id_hash']],on=['ticker','sym','id_hash'],validate='many_to_one')
    assert not u.duplicated(['ticker','date']).any()
    u=u.sort_values(['date','ticker'])
    out.mkdir(exist_ok=True,parents=True)
    u[['date','ticker','close','settlement','sym','id_hash','reference','gap_bp','within_half_cent']].to_csv(
        out/'clearing_matches.csv',index=False,float_format='%.8f')
    m.to_csv(E/'clearing_files.csv',index=False)
    x=x.merge(u[['date','ticker','gap_bp','within_half_cent']],how='left',on=['date','ticker'],validate='one_to_one')
    x['year']=x.date.str[:4]
    x['type']=x.ticker.eq('SPY').map({True:'SPY',False:'NO_VENDOR_VOLUME'})
    a=x.groupby(['type','year']).agg(requested=('ticker','size'),matched=('gap_bp','count'),
         near=('within_half_cent','sum'),over100bp=('gap_bp',lambda v:(v.abs()>100).sum())).astype(int)
    a.to_csv(E/'clearing_years.csv')
    print(a.groupby('type').sum())
    z=pd.read_csv(E/'quarter_review.csv').query('compared!="NEAR_PRICE"')
    b=z.merge(u[['date','ticker','settlement','reference']],on=['date','ticker'],how='left',validate='one_to_one')
    b['supported']=((b.reference-b.usd_per_share).abs()<.005001)&((b.reference-b.manager_per_share).abs()<.005001)
    b.to_csv(E/'clearing_quarters.csv',index=False,float_format='%.8f')
    alt=b[b.supported]
    print(alt[['date','ticker','reference']].to_string(index=False))
    assert set(alt.ticker)=={'CEPH-201110','BMC-201309','LSI-201405'} and len(alt)==3
    spy=u[(u.ticker=='SPY')&(u.date=='2009-07-16')].iloc[0]
    assert spy.reference==94.12 and spy.settlement=='2009-07-17'
    flags=u[u.gap_bp.abs()>100][['date','ticker','close','settlement','reference','gap_bp']]
    flags.to_csv(E/'clearing_flags.csv',index=False,float_format='%.8f')
    h=pd.read_csv(E/'volume_checks.csv').merge(u[['date','ticker','gap_bp','within_half_cent']],
        on=['date','ticker'],how='left',validate='one_to_one')
    h.to_csv(E/'clearing_activity.csv',index=False,float_format='%.8f')
    print(h.groupby('category').agg(keys=('date','size'),matched=('gap_bp','count'),near=('within_half_cent','sum')))
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
