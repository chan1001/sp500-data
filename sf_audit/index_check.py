"""Independent free spot checks, not replacements. Run after mirror extraction.
The ETF archives use distinct adjustment conventions and closing times.
"""
import hashlib,io,zipfile,sys,urllib.request
from pathlib import Path
import pandas as pd,numpy as np,duckdb
import replay as r
K='https://raw.githubusercontent.com/masaok/kaggle-boris-huge-stock-market-dataset/3397c3fddd868ddf3d6539c302771dba2ccc788d/'
Q='https://raw.githubusercontent.com/QuantConnect/Lean/e23bda5de6d46707d07a4919d153ee16e3253cdd/Data/equity/usa/'
def fetch(url,sha):
    with urllib.request.urlopen(url,timeout=60) as h:raw=h.read(2000000)
    assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==sha
    return io.BytesIO(raw)
def main(db):
    with duckdb.connect() as c:
        c.read_parquet(str(db/'data/prices.parquet')).create_view('p')
        raw=c.execute("""select date,close from p where ticker='SPY' order by date""").df().set_index('date').close
    q=fetch(Q+'daily/spy.zip','c2f70b13f8ea360b6ad11711cefedfedfc511a2a')
    with zipfile.ZipFile(q) as z:
        other=pd.read_csv(z.open('spy.csv'),header=None)
        other.index=pd.to_datetime(other[0],format='%Y%m%d %H:%M')
        other=other[4]/10000
    check=[];examples=[]
    for symbol,sha in [('SPY','a59d3df5ea2b36c85b52b33876f9868feb2f7eae'),('GLD','1f117dff5667f9c1e5df8be1fb8483197178fd01'),('BBY','770a7e4a3e8c02fa3b419efc7495da6d17aae231'),('OKE','451067cb2ef2eaac569f23a89e58d7b8b5534582')]:
        t=fetch(K+('ETFs/' if symbol in ('SPY','GLD') else 'Stocks/')+symbol.lower()+'.us.txt',sha)
        ext=pd.read_csv(t,parse_dates=['Date']).set_index('Date').Close.reindex(r.D)
        own=pd.Series(r.G if symbol=='GLD' else r.A[:,r.ix[symbol]],index=r.D)
        gap=1e4*(own.pct_change(fill_method=None)-ext.pct_change(fill_method=None))
        gap=gap['2006':].dropna()
        check.append([symbol,gap.index.min(),gap.index.max(),len(gap),gap.abs().median(),gap.abs().quantile(.99),gap.abs().max(),sum(gap.abs()>100)])
        if symbol in ('BBY','OKE'):
            flags=pd.read_csv(r.O/'independent_flags.csv')
            for d in flags.loc[flags.SF_held&(flags.ticker==symbol),'date']:
                assert abs(gap.loc[d])<1.
                examples.append([symbol,d,gap.loc[d],None,None])
        if symbol=='SPY':
            for d in gap[gap.abs()>100].index:
                examples.append([symbol,d.strftime('%Y-%m-%d'),gap.loc[d],raw.loc[d],other.loc[d]])
    # Price-level disagreement on July 16. Compare both plausible closes without modifying inputs.
    # Daily MA bands & state are recalculated from scratch for every branch.
    d=pd.Timestamp('2009-07-16');i=r.D.get_loc(d)
    saved=r.S.copy();assert abs(raw.loc[d]-93.11)<.005 and abs(other.loc[d]-94.12)<.005
    report=[]
    for label in ['base','NVRED','SF']:
        def simulate(ratio):
            r.S=saved.copy();r.S[i]*=ratio
            r.fast=pd.Series(r.S).rolling(50).mean().values;r.ma=pd.Series(r.S).rolling(200).mean().values
            return r.replay(label,'scenario')
        x,_,sig,_,ck=simulate(1)
        y,_,sig2,_,ck2=simulate(other.loc[d]/raw.loc[d])
        report.append([label,sig!=sig2,ck!=ck2,abs(x-y).max(),r.metrics(y)[0]-r.metrics(x)[0]])
    tables=[('cross_archive',check,'symbol start end pairs median_bp p99_bp worst_bp above100'),('cross_dates',examples,'symbol date diff_bp raw_spy qc_spy'),('spy_sensitivity',report,'model actions_changed monthly_inputs_changed max_nav_gap cagr_difference_pp')]
    for name,rows,cols in tables:
        a=pd.DataFrame(rows,columns=cols.split())
        a.to_csv(r.O/(name+'.csv'),index=False)
        print(name,a.to_string(index=False))
if __name__=='__main__':main(Path(sys.argv[1]))
