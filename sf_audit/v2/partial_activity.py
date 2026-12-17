"""Reconfirm nonzero activity on stock review dates with no vendor size.
Reported TotalVolume is for one off-exchange facility only. Never write it to the price panel.
"""
from pathlib import Path
import hashlib,sys,pandas as pd
from finra_activity import validate
E=Path(__file__).resolve().parent/'evidence'
def run(cache):
    b=pd.read_csv(E/'volume_checks.csv').query("category=='partial'")
    f=pd.read_csv(E/'trf_manifest.csv')
    h=pd.read_csv(E/'trf_prints.csv')
    t=b.merge(h,on=['date','ticker'],validate='one_to_one').merge(f,on='date',validate='many_to_one')
    assert len(b)==len(t)==52 and t.positive_print.all()
    vals=[]
    for rec in t.itertuples():
        data=(cache/rec.file).read_bytes()
        assert hashlib.sha256(data).hexdigest()==rec.sha256
        report=validate(data,rec.date.replace('-',''))
        vals.append(report[rec.symbol])
    assert min(vals)>0
    u=t[['date','ticker','symbol','file','targets','disposals','dec_sf']].assign(facility_total_shares=vals)
    u.to_csv(E/'partial_activity.csv',index=False)
    print('partial facility',len(u),u.facility_total_shares.min(),u.facility_total_shares.max())
    print(u[u.dec_sf>0].to_string(index=False))
if __name__=='__main__':run(Path(sys.argv[1]))
