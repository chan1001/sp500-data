"""Extract sector witnesses for the 32 originally undated decisions, never use post-formation files."""
from extract_sector import norm,code
import hashlib,sys,re
from pathlib import Path
import pandas as pd
from lxml import html
V=Path(__file__).resolve().parent
E=V/'evidence'
def extract(cache):
    aliases={}
    for line in (V/'issuer_aliases.txt').read_text().splitlines():
        n,labels=line.split(' ',1)
        aliases[n]=[norm(z) for z in labels.split('|')]
    pending=pd.read_csv(E/'early_keys.csv')
    assert len(pending)==32 and not pending.duplicated().any()
    source=pd.read_csv(V/'vanguard.csv')
    obs=[]
    for r in source.itertuples():
        body=(cache/(r.url.split('/')[-2]+'.htm')).read_bytes()
        assert hashlib.sha256(body).hexdigest()==r.sha256
        s=norm(html.fromstring(body).text_content())
        hits=list(re.finditer(r'vanguard (.{4,29}?) index fund *schedule of investments',s))
        for j,m in enumerate(hits):
            sector=code(m.group(1))
            piece=s[m.end():hits[j+1].start() if j+1<len(hits) else m.end()+28000]
            piece=re.split(' total common stocks | total investments ',piece)[0]
            for k in pending.ticker.unique():
                if sector in ('Ftse Social','Calvert Social') or 'Cap' in sector:continue
                hit=next((alias for alias in aliases[k] if alias in piece),None)
                if hit is not None:obs.append([r.filed,r.period,k,sector,hit.strip(),r.url])
    history=pd.DataFrame(obs,columns='known_by period ticker sector alias url'.split())
    z=pending.merge(history,on='ticker')
    z=z[(z.known_by<z.date)&((pd.to_datetime(z.date)-pd.to_datetime(z.known_by)).dt.days<=450)]
    assert not z.duplicated(['date','ticker','known_by']).any()
    z=z.sort_values('known_by').drop_duplicates(['date','ticker'],keep='last').sort_values(['date','ticker'])
    print(z.groupby(['ticker','sector']).size())
    print('unmatched',pending.merge(z,on=['date','ticker'],how='left').query('sector.isna()')[['date','ticker']])
    z.to_csv(E/'vanguard_matches.csv',index=False)
if __name__=='__main__':extract(Path(sys.argv[1]))
