"""Additional EDGAR 13F valuation evidence on all quarter-end disagreements.
Take the largest ordinary share record for each manager to reduce rounding ambiguity.
"""
from pathlib import Path
import re,sys,hashlib
import pandas as pd
V=Path(__file__).resolve().parent
E=V/'evidence'
ids=dict(CPQ='204493100',GTW='367626108',TWX='887315109',MOLX='608554101',
   NSM='637640103',NOVL='670006105',LSI='502161102',CEPH='156708109',
   BMC='055921100',JCI='478366107')
def vg_rows(text,code,period):
    if period<'2013':
        p=re.compile(r'^(.*?)\s+COM\s+'+code+r'\s+(\d+)\s+(\d+)\s*SH',re.M)
        for name,a,b in p.findall(text):
            if period=='2003-06-30':a,b=b,a
            yield int(b),int(a)*1000,name.strip()
    else:
        for item in text.split('<INFOTABLE>')[1:]:
            if '<CUSIP>'+code+'</CUSIP>' not in item or '<PUTCALL>' in item:continue
            def m(k):return item.split('<'+k+'>',1)[1].split('</',1)[0]
            assert m('TITLEOFCLASS')=='COM' and m('SSHPRNAMTTYPE')=='SH'
            yield int(m('SSHPRNAMT')),int(m('VALUE'))*1000,m('NAMEOFISSUER')
def run(cache):
    man=pd.read_csv(V/'manager_vg.csv')
    assert len(man)==man.period.nunique()==8
    x=pd.read_csv(E/'quarter_review.csv').query('compared!="NEAR_PRICE"')
    rows=[]
    for t in man.itertuples():
        p=(cache/t.filename).read_bytes()
        assert hashlib.sha256(p).hexdigest()==t.sha256
        text=p.decode('latin1').upper()
        for q in x[x.period==t.period].itertuples():
            k=q.ticker.split('-')[0]
            rec=list(vg_rows(text,ids[k],t.period))
            assert rec,(k,t.period)
            qty,usd,name=max(rec)
            assert qty>=3000000 and t.filed>q.period
            price=usd/qty
            rows.append([q.date,q.ticker,t.filed,name,qty,usd,price,abs(price-q.usd_per_share)<.005+500/qty])
    b=pd.DataFrame(rows,columns='date ticker vg_filed vg_name vg_shares vg_usd vg_price vg_near_fund'.split())
    y=x.merge(b,on=['date','ticker'],validate='one_to_one').sort_values(['date','ticker'])
    assert len(y)==13
    y.to_csv(E/'manager_cross.csv',index=False,float_format='%.8f')
    print(y[['date','ticker','close','usd_per_share','manager_per_share','vg_price','vg_near_fund']].to_string(index=False))
if __name__=='__main__':run(Path(sys.argv[1]))
