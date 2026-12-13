"""Balogh Layline V430 CC BY 4.0. Streaming redacted projections, no field-based dedup."""
import csv,io,json,sys,gzip,zipfile,re,collections,hashlib,concurrent.futures
from pathlib import Path
M=json.load(open('lab62/source/manifest.json'));D=Path(sys.argv[1]);O=Path('lab62/slices');O.mkdir(exist_ok=True)
fields=dict(header='acceptanceDatetime type period dateOfFilingDateChange companyCik ownerCik issuerCik',
submission='acceptanceDatetime filerCik type period dateOfFilingDateChange ownerCik issuerCIK documentType periodOfReport dateOfOriginalSubmission notSubjectToSection16 issuerCik issuerTradingSymbol remarks',
reportingowner='filerCik rptOwnerCik isDirector isOfficer isTenPercentOwner isOther officerTitle otherText',
nonderiv='filerCik transactionType tableRow securityTitle transactionDate deemedExecutionDate transactionFormType transactionCode equitySwapInvolved transactionTimeliness transactionShares transactionPricePerShare transactionAcquiredDisposedCode sharesOwnedFollowingTransaction directOrIndirectOwnership natureOfOwnership',
footnotes='filerCik id content')
patterns={'private':r'private|placement|subscription|negotiated|purchase agreement','plan':r'10b5|trading plan|payroll|employee stock|reinvest|401\s*\(?k','market':r'open.market','related':r'affiliat|family|spouse|wife|husband|trust|partner|indirect|disclaim|beneficial|controlled','other':r'grant|award|vested|option|exercise|tax|conversion|gift|compensation','executive':r'\b(?:ceo|cfo|coo|chief|president)\b'}
rx=[(k,re.compile(v,re.I)) for k,v in patterns.items()]
def tag(v):
    return hashlib.sha256(v.encode()).hexdigest()[:24] if v else ''
def compact(v):
    return tag(v)+''.join('|'+k for k,t in rx if t.search(v)) if v else ''
def run(k):
    csv.field_size_limit(16000000);m=M[k];path=D/('lit_'+k+'.zip')
    a=dict(key=k,rows=0,bad_width=0,no_date=0,replacement=0,selected=0,shape={},years={},bad_target=0)
    try:
        assert m['status']=='verified' and path.stat().st_size==m['bytes']
        with path.open('rb') as z:assert hashlib.file_digest(z,'sha256').hexdigest()==m['sha256']
        with zipfile.ZipFile(path) as z:
            err=z.read('lit_'+k+'_errors.csv')
            a['error_sha256']=hashlib.sha256(err).hexdigest();a['error_lines']=len(err.splitlines())
            a['error_accns']=sorted(set(re.findall(r'\d{10}-(?:18|24)-\d{6}',err.decode('utf8','replace'))))
            with io.TextIOWrapper(z.open(m['member']),encoding='utf-8-sig',errors='replace',newline='') as f,gzip.GzipFile(str(O/(k+'.csv.gz')),'wb',compresslevel=4,mtime=0) as g,io.TextIOWrapper(g,encoding='utf8',newline='') as out:
                reader=csv.reader(f);h=next(reader);assert h==m['columns'];j=h.index('filingDate')
                names=['URL','accessionNumber','filingDate']+fields[k].split()+[x for x in h if x.endswith('Fn')]
                ids=[h.index(i) for i in names];redact=[i for i,t in enumerate(names) if t in ('content','natureOfOwnership','otherText','officerTitle','remarks')]
                w=csv.writer(out);w.writerow(['url_hash' if t=='URL' else t+'_tag' if i in redact else t for i,t in enumerate(names)])
                for row in reader:
                    a['rows']+=1
                    if len(row)!=len(h):
                        a['bad_width']+=1;continue
                    d=row[j]
                    if len(d)>=8 and d[:4].isdigit():
                        y=d[:4];mo=d[4:6] if d[4].isdigit() else d[5:7]
                    else:
                        m0=re.match(r'(\d{1,2})[/.-]\d{1,2}[/.-](\d{4})',d)
                        if not m0:a['no_date']+=1;continue
                        mo,y=m0.groups()
                    a['years'][y]=a['years'].get(y,0)+1
                    if y not in ('2018','2024'):continue
                    if len(a['shape'])<4:a['shape'][re.sub('[0-9]','9',d)[:20]]=True
                    if mo not in ('10','11','12'):continue
                    v=[row[i] for i in ids];a['replacement']+=int(any('\ufffd' in x for x in v))
                    if not re.fullmatch(r'\d{10}-?\d{2}-?\d{6}',v[1]):a['bad_target']+=1;continue
                    v[0]=tag(v[0])
                    for i in redact:v[i]=compact(v[i])
                    w.writerow(v);a['selected']+=1
            a['crc_verified']=True
        target=O/(k+'.csv.gz');a['size']=target.stat().st_size
        assert a['selected'] and a['size']<48000000
        with target.open('rb') as f:a['sha256']=hashlib.file_digest(f,'sha256').hexdigest()
        a['status']='projected'
    except Exception as ex:
        a.update(status='failed',error=type(ex).__name__)
        (O/(k+'.csv.gz')).unlink(missing_ok=True)
    (O/(k+'.json')).write_text(json.dumps(a,indent=1)+'\n')
    print(k,a['status'],a['rows'],a['selected'],flush=True)
if __name__=='__main__':
    with concurrent.futures.ProcessPoolExecutor(max_workers=3) as pool:list(pool.map(run,fields))
