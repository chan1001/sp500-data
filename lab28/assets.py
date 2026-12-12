"""Annual USD observations only. Keep quarantined years in raw file."""
from pathlib import Path
import sys,pandas as pd,numpy as np,duckdb
o=Path('lab28')
def annual(name):
    a=pd.read_csv(o/name,index_col=0)
    assert list(a.index)==list(range(1928,2026)) and np.isfinite(a.values).all()
    return a
r=annual('annual.csv')
v=annual('reference_wealth.csv')
assert r.columns.equals(v.columns) and (r>-1).all().all()
err=10000*(v/v.shift().fillna(100)-1-r)
bad=err.loc[1970:].abs().max(axis=1).gt(2)
assert list(bad[bad].index)==[2025]
safe=r.loc[1970:2024]
safe.to_csv(o/'common.csv',float_format='%.4f')
p=Path(sys.argv[1])/'input/data/prices.parquet'
spy=duckdb.connect().execute("select year(date) y,arg_max(adj_close,date) px from read_parquet(?) where ticker='SPY' and year(date)<=2025 group by 1 order by 1",[str(p)]).df().set_index('y').px.pct_change()
g=pd.read_csv('evidence/inputs/pink_sheet_gold_monthly_1971_2025.csv')
gold=g[g.Date.str.endswith('-12')].set_index(g.loc[g.Date.str.endswith('-12'),'Date'].str[:4].astype(int)).Price.pct_change()
b=pd.read_csv('evidence/inputs/fred_TB3MS_2004_2025.csv')
b=b.groupby(b.date.str[:4].astype(int)).TB3MS.agg(['size','mean'])
z=pd.DataFrame({'cum_max_bp':err.abs().max(axis=1),'spy_minus_stock_bp':1e4*(spy-r.sp500_tr),'dec_avg_minus_gold_bp':1e4*(gold-r.gold_price),'fred_minus_bill_bp':1e4*(b['mean'].where(b['size']==12)/100-r.bill3m_proxy)})
z.rename_axis('year').to_csv(o/'annual_checks.csv',float_format='%.3f')
print(z.loc[1970:].abs().describe(),z.tail(2))
print(safe.groupby(safe.index//10*10).apply(lambda x: (1+x).prod()**(1/len(x))-1))
