"""Infer quarter-end valuation per share from public SEC fund reports.
Targets prices with unavailable volume. No volume, liquidity or daily official close is imputed.
"""
from pathlib import Path
import re,sys,hashlib
import pandas as pd,duckdb
from lxml import html
from extract_sector import norm
V=Path(__file__).resolve().parent
E=V/'evidence'
def rows(data,ext):
    if ext=='txt':
        text=re.sub('<[^>]*>',' ',data.decode('latin-1'))
        if 'Nextel Communications, Inc.' in text and '15,952,145' in text:
            text=re.sub(r'Nextel Communications, Inc\.[^0-9]{1,420}(?=107,603 +\$ +15,952,145)','Nextel Communications Inc Class A ',text)
        text=re.sub(r'Affiliated Computer\s+Services, Inc. \(Class A\)\s+\(a\)','Affiliated Computer Services Inc Class A ',text,flags=re.I)
        lines=text.splitlines()
        for j,line in enumerate(lines):
            label=line.strip()
            if len(label)<110 and re.search('[0-9][0-9,]+ *$',label) and j:
                if (not re.match('[* ]*[a-zA-Z]',label) or label.startswith(('Corp','Company','Co.','Inc.','Group','Holdings','&','Class','Technolog','International','Biosystems','Systems','Communications','Santa Fe','Services','Financial','Computer','Laboratories','Industries','Walt','Bancorp','Pharmaceuticals','A)','Broadcasting','First Capital','Capital Corp','Fe Corp','Conversion','Products','Networks','Trust','Casualty','Tea Co','General Division','Associates class','Associates Class','Associates Inc'))) and not re.search(r'[0-9,]{3}$',lines[j-1].strip()):
                    label=lines[j-1].strip()+' '+label
                yield label
    else:
        root=html.fromstring(data)
        for tr in root.iter('tr'):
            if any(True for _ in tr.iterdescendants('tr')):continue
            yield ' '.join(' '.join(c.text_content().split()) for c in tr if isinstance(c.tag,str))
def extract(data,ext,unit=1):
    pat=re.compile(r'^(.{1,115}?) +([1-9][0-9,]+) +\$? *([1-9][0-9,]+)[ *]*$')
    for line in rows(data,ext):
        line=' '.join(line.split()).replace('$',' ')
        match=pat.fullmatch(line)
        if not match:continue
        name=norm(match[1])
        a,b=[int(v.replace(',','')) for v in match.groups()[1:]]
        if 0.01<b*unit/a<10000 and a>=100 and len(name)>4:yield (name,a,b*unit)
def run(cache,vfi,spy,screen):
    man=pd.concat([pd.read_csv(V/'early_funds.csv'),pd.read_csv(V/'sec_manifest.csv'),pd.read_csv(V/'vfi_manifest.csv')])
    other=pd.read_csv(V/'spy_manifest.csv')
    other['period']=other.reportDate
    correct={'2011-08-26':'2011-06-30','2015-06-08':'2015-03-31'}
    man['period']=[correct.get(t.filingDate,t.reportDate) for t in man.itertuples()]
    assert not man.period.duplicated().any()
    with duckdb.connect() as db:
        db.read_parquet(str(screen)).create_view('s')
        q=db.sql("""with cal as (select max(date) date from s group by year(date),quarter(date))
         select last_day(date)::varchar as period, date::varchar as date, ticker,close,source
         from s join cal using(date) where price_pass and volume is null order by 1,3""").df()
    names={}
    for line in (V/'old_labels.txt').read_text().splitlines():
        k,aliases=line.split(' ',1)
        names[k]=[norm(a) for a in aliases.split('|')]
    specific={'H-200704':['Realogy'],'WB-200812':['First Union','Wachovia'],
        'MIR-200005':['Mirage Resorts'],'AFS-A-200011':['Associates First Capital']}
    out=[]
    for f in pd.concat([man,other]).itertuples():
        block=q[q.period==f.period]
        if not len(block):continue
        typ='VFI' if '/36405/' in f.url else 'SPY' if '/884394/' in f.url else 'SECTOR'
        file={'SECTOR':cache,'SPY':spy,'VFI':vfi}[typ]/f.url.split('/')[-1]
        data=file.read_bytes()
        assert hashlib.sha256(data).hexdigest()==f.sha256
        if typ=='VFI':
            # Each filing includes many portfolios. Only the 500 Index Fund schedule,
            # in thousands of dollars, is admissible. Boundaries use the hashed sources.
            s=(html.fromstring(data).text_content() if file.suffix=='.htm' else data.decode('latin-1'))
            left=538800 if f.period=='2002-12-31' else 0
            anchor=s.upper().index('500 INDEX FUND',left)
            start=re.search(r'COMMON STOCKS\s*\(99',s[anchor:],re.I).start()+anchor
            end=s.upper().index('TOTAL COMMON STOCKS',start)
            assert '500 INDEX FUND' in s[start-1500:end].upper() and 'JOHNSON CONTROLS' in s[start:end].upper()
            records=set(extract(s[start:end].encode('latin-1','ignore'),'txt',1000))
            assert len(records)>380,(file,len(records))
        else:
            records=set(extract(data,file.suffix[1:]))
        for t in block.itertuples():
            root=re.sub('-[0-9]{6}$','',t.ticker)
            aliases=[norm(x) for x in specific[t.ticker]] if t.ticker in specific else names.get(root,[])
            if t.ticker=='WB-200812' and t.date<'2001-09-01':aliases=[norm('First Union')]
            if t.ticker=='PHA-200304' and t.date=='2000-03-31':aliases=[norm('Monsanto Co')]
            if t.ticker=='MEE-201106' and t.date<'2000-11-01':aliases=[norm('Fluor Corp')]
            candidates={z for z in records if any(a in z[0] for a in aliases)}
            if typ=='VFI':
                if root in ('ACV','MOLX','SKYD','TAP'):candidates={z for z in candidates if ' class a ' not in z[0]}
                if root=='WCOEQ':candidates={z for z in candidates if ' mci ' not in z[0]}
            if len(candidates)!=1:continue
            entity,n,v=next(iter(candidates))
            diff=abs(v/n-t.close)
            status='CORROBORATED_VALUE' if diff<=.005+(500 if typ=='VFI' else 1)/n else 'CHECK_UNIT_OR_MARK'
            out.append([t.date,t.ticker,t.close,t.source,entity.strip(),n,v,v/n,diff,status,f.filingDate,f.period,typ])
    x=pd.DataFrame(out,columns='date ticker close source fund_label shares amount usd_per_share abs_diff status filed report_end family'.split())
    y=x[x.family=='SPY']
    x=x[x.family!='SPY'].sort_values(['date','ticker'])
    assert x.duplicated(['date','ticker']).sum()==0 and not y.duplicated(['date','ticker']).any()
    y.to_csv(E/'parallel_marks.csv',index=False,float_format='%.8f')
    missing=q.merge(x[['date','ticker']],on=['date','ticker'],how='left',indicator=True).query('_merge=="left_only"')
    missing.drop(columns='_merge').to_csv(E/'unmatched_marks.csv',index=False)
    print('parallel',y.status.value_counts().to_dict(),'unmatched',len(missing))
    x.to_csv(E/'fund_marks.csv',index=False,float_format='%.8f')
    print('reports',len(set(man.period)&set(q.period)),len(q[q.period.isin(man.period)]))
    print(x.groupby('status').size(),x.ticker.nunique())
    print(x[x.status!='CORROBORATED_VALUE'][['date','ticker','close','fund_label','usd_per_share']].head(12))
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
