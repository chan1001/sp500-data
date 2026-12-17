"""Apply only already filed sector evidence to candidate prefixes, keeping fallbacks explicit."""
import sys
from pathlib import Path
import pandas as pd
BASE=Path(__file__).resolve().parent
E=BASE/'evidence'
COMM='Communication Services';IT='Information Technology';DISC='Consumer Discretionary'
FIN='Financials';RE='Real Estate';STAP='Consumer Staples';TEL='Telecommunication Services'
KNOWN=[COMM,IT,DISC,FIN,RE,STAP,TEL,'Energy','Health Care','Industrials','Utilities','Materials']
def determine(t,wit):
    n,o,d=t.ticker,t.old_sector,t.date
    if wit:when,sector,src,entity=wit
    else:when,sector,src,entity='',o,'STATIC_UNVERIFIED',n
    if d>='2018-09-24' and n in 'META GOOG GOOGL ATVI EA NFLX TWTR TRIP'.split() and (not when or when<'2018-09-24'):
        when,sector,src='2018-09-24',COMM,'MOVE18'
    if d>='2023-03-20' and (not when or when<'2023-03-20'):
        if n in ['TGT','DLTR','DG']:when,sector,src='2023-03-20',STAP,'MOVE23'
        if n in 'MA V PYPL GPN FIS FISV JKHY CPAY'.split():when,sector,src='2023-03-20',FIN,'MOVE23'
    if d>='2016-09-19' and n in 'BXP EQIX DLR CBRE AIV AMT'.split() and (not when or when<'2016-09-19'):
        when,sector,src='2016-09-19',RE,'MOVE16'
    if not wit and t.ticker=='SHLD-201810' and '2005-03-24'<d<'2005-06-06':
        sector,src,when,entity=DISC,'SIC_PROXY','2005-03-24','Sears Holdings (SIC 5311)'
    elif not wit:
        raise ValueError(('undated sector',d,n))
    if sector not in KNOWN:src='UNMAPPED'
    return [d,t.rank,n,o,sector,src,when,entity]
def build(w=None):
    df=pd.read_csv(E/'leaders.csv')
    wiki=pd.read_csv(w,keep_default_na=False) if w else pd.DataFrame()
    etf=pd.read_csv(E/'etf_history.csv')
    hist={}
    for t in wiki.itertuples():
        if t.date=='2023-03-07' or t.sector not in KNOWN:continue
        hist.setdefault(t.ticker,[]).append([t.date,t.sector,'SNAPSHOT',t.company])
    for t in etf.itertuples():
        hist.setdefault(t.ticker,[]).append([t.filingDate,t.sector,'FUND',t.alias])
    for t in pd.read_csv(BASE/'inclusions.csv').itertuples():
        hist.setdefault(t.ticker,[]).append([t.start,t.sector,'ADDITION',t.ticker])
    for k in hist:hist[k].sort(reverse=True)
    secondary={(t.date,t.ticker):[t.known_by,t.sector,'VANGUARD',t.alias] for t in
               pd.read_csv(E/'vanguard_matches.csv').itertuples()}
    rows=[]
    for date,group in df.groupby('date'):
        sectors=set()
        for t in group.itertuples():
            matches=[x for x in hist.get(t.ticker,[]) if (x[0]<date or (x[2]=='ADDITION' and x[0]==date)) and (pd.Timestamp(date)-pd.Timestamp(x[0])).days<=450]
            # Prefer an actual sector fund observation to community-maintained labels.
            matches.sort(key=lambda x:x[2]=='SNAPSHOT')
            chosen=determine(t,matches[0] if matches else secondary.get((date,t.ticker)))
            rows.append(chosen)
            sectors.add(chosen[4])
            if t.rank>=6 and len(sectors)>=3:break
        assert len(sectors)>=3
    book=pd.DataFrame(rows,columns='date rank ticker old_sector sector source known_by company'.split())
    return book
if __name__=='__main__':
    x=build(Path(sys.argv[1]) if len(sys.argv)>1 else None)
    print(x.groupby('source').size())
    print(x[x.source.isin(['UNMAPPED','SIC_PROXY'])].groupby('ticker').date.agg(['min','max','size']).to_string())
    print('DIFFER',x[(x.sector!=x.old_sector)&(x.ticker!=x.old_sector)].groupby(['ticker','sector']).date.agg(['min','max']).to_string())
    x.to_csv(E/'groups.csv',index=False)
