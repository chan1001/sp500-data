"""Rehydrate SLX19 observations pinned in SLX12. No new master or current ticker mapping."""
from pqm_signal_lab_slx12 import read,cik,norm,SOURCES
from pathlib import Path
import pandas as pd,json,urllib.error
P=Path('lab72/source')
r={'pinned':{k:SOURCES[k] for k in ('obs','sec')}}
try:
    obs,r['obs']=read('obs');sec,r['sec']=read('sec')
    obs['cik']=obs.issuer_cik.map(cik);sec['cik']=sec.issuer_cik.map(cik)
    master=sec.groupby('sec_id').cik.agg(lambda x:set(x.dropna())).to_dict()
    z=obs[obs.status.eq('mapped')&obs.in_ticker_history.str.lower().eq('true')&obs.sec_id.str.fullmatch('[A-Z]{2}[A-Z0-9]{9}[0-9]')&obs.cik.notna()].copy()
    z=z[z.apply(lambda x:master.get(x.sec_id)=={x.cik},axis=1)]
    z['ticker']=z.ticker.map(norm)
    z=z[['ticker','as_of','cik','sec_id']].drop_duplicates().sort_values(['ticker','as_of','cik','sec_id'])
    z.to_csv(P/'obs.csv.gz',index=False,compression=dict(method='gzip',mtime=0))
    r.update(rows=len(z),first=z.as_of.min(),last=z.as_of.max(),status='verified')
except Exception as e:
    r.update(status='hold',error=type(e).__name__)
    if isinstance(e,urllib.error.HTTPError):r['http']=e.code
(P/'links.json').write_text(json.dumps(r,indent=1)+'\n')
