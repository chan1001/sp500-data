"""Extract dated sector evidence. An ETF position supports a group, but is not a GICS license."""
from pathlib import Path
import hashlib,re,sys
import pandas as pd
from lxml import html
V=Path(__file__).parent
def norm(s):return ' '+re.sub('[^a-z0-9]+',' ',s.lower()).strip()+' '
def code(sec):
    s=norm(sec).strip()
    return {'healthcare':'Health Care','financial':'Financials','industrial':'Industrials',
            'technology':'Information Technology','telecommunications services':'Telecommunication Services',
            'telecom services':'Telecommunication Services','telecommunications':'Telecommunication Services'}.get(s,s.title())
def etfs(files,manifest):
    aliases={}
    for l in (V/'issuer_aliases.txt').read_text().splitlines():
        k,n=l.split(' ',1)
        assert k not in aliases
        aliases[k]=[norm(x) for x in n.split('|')]
    out=[]
    for t in manifest.itertuples():
        body=(files/t.url.split('/')[-1]).read_bytes()
        sha=hashlib.sha256(body).hexdigest()
        if hasattr(t,'sha256'):assert sha==t.sha256
        if t.url.endswith('.txt'):s=re.sub(r'<[^>]*>',' ',body.decode('latin-1'))
        else:s=html.fromstring(body).text_content()
        s=norm(s)
        matches=list(re.finditer(r' (consumer discretionary|consumer staples|energy|financials?|health care|industrials?|materials|technology|utilities|communication services|real estate) select sector spdr (?:r )?fund (?:schedule of investments|portfolio of investments)',s))
        report={'2011-08-26':'2011-06-30','2015-06-08':'2015-03-31'}.get(t.filingDate,t.reportDate)
        if report!=t.reportDate:
            import datetime
            assert norm(datetime.date.fromisoformat(report).strftime('%B %d, %Y')) in s
        sec={}
        for i,m in enumerate(matches):
            block=s[m.end():matches[i+1].start() if i+1<len(matches) else m.end()+10000]
            block=re.split(' total investments | total common stocks | total common stock ',block)[0]
            if len(block)>15000:continue
            for k,terms in aliases.items():
                hit=next((x for x in terms if x in block),None)
                if hit is not None:
                    key=code(m.group(1))
                    if k in ['Q-201103','BLS-200612','S-202004','TMUS'] and key=='Information Technology':
                        key='Telecommunication Services'
                    sec.setdefault(k,{})[key]=hit.strip()
        for n,keys in sec.items():
            if len(keys)==1:out.append([t.filingDate,report,n,*next(iter(keys.items()))])
        yield t.filingDate,sha,len(matches),len(sec)
    result=pd.DataFrame(out,columns='filingDate reportDate ticker sector alias'.split())
    result.sort_values(['filingDate','ticker']).to_csv(V/'evidence/etf_history.csv',index=False)
def wiki(files,manifest):
    cand=set(pd.read_csv(V/'evidence/leaders.csv').ticker)
    out=[]
    for t in manifest.itertuples():
        body=(files/(t.sha+'.csv')).read_bytes()
        # Normalize only a final newline from the GitHub text transport.
        sha=hashlib.sha256(body.rstrip(b'\r\n')).hexdigest()
        if hasattr(t,'sha256'):assert sha==t.sha256
        df=pd.read_csv(files/(t.sha+'.csv'),dtype=str,keep_default_na=False,on_bad_lines="skip")
        syms={}
        for row in df.itertuples(index=False,name=None):
            if not row[2].strip():continue
            n=row[0].strip().replace('.','-')
            syms[n]=[row[1],code(row[2])]
        for n in sorted(cand):
            sym=re.sub('-[0-9]{6}$','',n)
            if n in ['AGN','AGN-201503'] and t.utc[:10]<'2015-03-17':sym='ACT' if n=='AGN' else 'AGN'
            elif n=='AGN-201503':continue
            elif n=='HWM':sym='AA' if t.utc[:10]<'2016-11-01' else 'ARNC' if t.utc[:10]<'2020-04-01' else n
            elif n=='META' and t.utc<'2022-06-09':sym='FB'
            elif n=='BKNG' and t.utc<'2018-02-27':sym='PCLN'
            elif n=='ANDV-201809' and t.utc<'2017-08-01':sym='TSO'
            elif n=='CTRA' and t.utc<'2021-10-01':sym='COG'
            elif n=='BBWI' and t.utc<'2021-08-03':sym='LB'
            elif n=='DINO' and t.utc<'2022-03-15':sym='HFC'
            elif n=='GAP' and t.utc<'2024-08-22':sym='GPS'
            elif n=='SKYD' and t.utc<'2025-08-07':sym='PARA'
            if sym in syms:out.append([t.utc[:10],n,sym,*syms[sym]])
        yield t.utc,sha
    result=pd.DataFrame(out,columns='date ticker symbol company sector'.split())
    # Save only matched observations, never the full vendor file.
    result.to_csv(files/'parsed.csv',index=False)
if __name__=='__main__':
    f=Path(sys.argv[1])
    present=(V/'sec_manifest.csv').exists()
    m=pd.read_csv(V/'sec_manifest.csv' if present else f/'sources.csv')
    q=pd.DataFrame(etfs(f,m),columns='filingDate sha256 sections names'.split())
    print(q[q.sections<8].to_string(index=False))
    if not present:m.merge(q,on='filingDate',validate='one_to_one').to_csv(V/'sec_manifest.csv',index=False)
    if len(sys.argv)<3:sys.exit(0)
    g=Path(sys.argv[2])
    present=(V/'snapshots.csv').exists()
    n=pd.read_csv(V/'snapshots.csv' if present else g/'revisions.csv')
    s=pd.DataFrame(wiki(g,n),columns=['utc','sha256'])
    if not present:n.merge(s,on='utc',validate='one_to_one').to_csv(V/'snapshots.csv',index=False)
