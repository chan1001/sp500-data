"""Resolve fund-mark exceptions with another EDGAR filer. These checks do not create prices."""
import sys,re,hashlib
from pathlib import Path
import pandas as pd
from extract_sector import norm
V=Path(__file__).resolve().parent
E=V/'evidence'
def holdings(content,period):
    # The State Street tables in this collection change units at 2003-12-31.
    text=content.decode('latin-1').upper()
    if period=='2001-03-31':assert 'MARCH 31, 2001' in text
    if period>='2013-06-30':
        for item in text.split('<INFOTABLE>')[1:]:
            if '<PUTCALL>' in item:continue
            def m(k):return item.split('<'+k+'>',1)[1].split('</',1)[0]
            if 'COM' not in m('TITLEOFCLASS'):continue
            yield norm(m('NAMEOFISSUER')),int(m('VALUE'))*1000,int(m('SSHPRNAMT'))
    else:
        scale=1 if period<'2003-12' else 1000
        text=re.sub(r'COMMON EQUITY\s*\n\s*SHARES','COM',text)
        pat=re.compile(r'^(.{3,49}?)\s+([A-Z0-9]{8,9})\s+([0-9,.]+)\s+([0-9,]+)(?:\s|$)')
        text=re.sub(r'(?m)^(COMPAQ COMPUTER|COMVERSE|QUINTILES|AMERICAN PWR|MERCURY|NEXTEL|SUN MICROSYSTEMS|VERITAS|GENZYME CORP +COM|COMVERSE TECHNOLOGY +COM) *\n *',r'\1 ',text)
        text=re.sub(r'(?m)^(COMPAQ COMPUTER|COMVERSE|QUINTILES|AMERICAN PWR|MERCURY|NEXTEL|SUN MICROSYSTEMS|VERITAS) *\n',r'\1 ',text)
        for line in text.splitlines():
            m=pat.search(line)
            if not m or re.search('NOTE | CALL | PUT |BOND ',line):continue
            if norm(m[1]).strip()=="national common" and m[2]!='637640103':continue
            if m[1].startswith('CEPHALON') and m[2][:8]!='15670810':continue
            amt=float(m[3].replace(',',''))*scale
            num=int(m[4].replace(',',''))
            if num>0 and amt>0:yield norm(m[1]),amt,num
def run(cache):
    x=pd.read_csv(E/'fund_marks.csv').query('status=="CHECK_UNIT_OR_MARK"').rename(columns={'report_end':'period'})
    q=pd.concat([x,pd.read_csv(E/'unmatched_marks.csv')],ignore_index=True)
    assert len(q)==187
    q['match_key']=q.ticker.str.split('-').str[0]
    patterns={k:v.split('|') for k,v in (l.split(' ',1) for l in (V/'mark_names.txt').read_text().splitlines())}
    output=[]
    files=pd.read_csv(V/'manager_manifest.csv')
    assert files.period.is_unique and set(files.period)==set(q.period)
    for f in files.itertuples():
        content=(cache/f.filename).read_bytes()
        assert hashlib.sha256(content).hexdigest()==f.sha256
        records=set(holdings(content,f.period))
        assert len(records)>1000,(f.period,len(records))
        for row in q[q.period==f.period].itertuples():
            if row.match_key not in patterns:continue
            pats=[norm(k).rstrip() for k in patterns[row.match_key]]
            matches={v for v in records if any(v[0].startswith(name) for name in pats)}
            if row.match_key=='T':matches={v for v in matches if v[0].strip()=='at t corp com'}
            if len(matches)!=1:
                print(f.period,row.ticker,[s[0] for s in sorted(matches)][:3]);continue
            name,amt,n=next(iter(matches))
            val=amt/n
            eps=.005+(1 if f.period<'2003-12' else 500)/n
            ref=abs(val-row.close)<=eps
            alt=abs(val-row.usd_per_share)<=eps
            status='BOTH_NEAR' if ref and alt else 'NEAR_PRICE' if ref else 'NEAR_FUND' if alt else 'UNRESOLVED'
            output.append([row.ticker,row.date,name.strip(),amt,n,val,f.filed,status])
    labels='ticker date line_label value_usd shares manager_per_share manager_filed compared'.split()
    r=pd.DataFrame(output,columns=labels)
    z=q[['date','ticker','period','close','usd_per_share']].merge(r,on=['date','ticker'],how='left',validate='one_to_one')
    z['compared']=z.compared.fillna('NO_UNIQUE_MATCH')
    z.sort_values(['date','ticker']).to_csv(E/'quarter_review.csv',index=False,float_format='%.8f')
    print(z.groupby('compared').size().to_dict())
    print(z[z.compared=='NO_UNIQUE_MATCH'].groupby('match_key' if 'match_key' in z else 'ticker').size().to_dict())
if __name__=='__main__':run(Path(sys.argv[1]))
