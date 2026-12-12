"""Audit cached OCF minus income. Candidate inputs only, no strategy."""
from normalize import flow,D,read,require
from pathlib import Path
import gzip,json,sys,collections,math,pandas as pd
out=Path('lab28')
proof={(r['date'],r['ticker'],r['candidate']) for r in json.load(gzip.open('lab19/results/identity_proofs.json.gz')) if r['stable'] and r['agrees'] and 0<r['age']<=365 and r['last']<r['date']}
rows=[];tags=collections.Counter()
for i in range(8):
    audits={(r["date"],r["ticker"],r["cik"]):r["evidence"] for r in read(Path(sys.argv[1])/f"slx17a-{i}/audit.json")}
    for row in read(Path(sys.argv[1])/f"clean/slx17a-{i}/panel.json")["rows"]:
        ev=audits.get((row["date"],row["ticker"],row["cik"]),{});tags.update(x['tag'] for xs in ev.values() for x in xs)
        k=(row['date'],row['ticker'],row['cik'])
        r=dict(date=k[0],ticker=k[1],cik=k[2],prior=k in proof,matched=False)
        rows.append(r)
        if not k[2] or not all(ev.get(t) for t in ('cash_ttm_change','profit_ttm_change')):continue
        cash,profit=ev['cash_ttm_change'],ev['profit_ttm_change']
        try:
            cut=D(k[0])
            c,_,end=flow(cash[:-1],cut);p,_,ep=flow(profit[:-1],cut)
            require(cash[0]['tag']=='NetCashProvidedByUsedInOperatingActivities' and profit[0]['tag']=='NetIncomeLoss')
            require(end==ep and [(x['start'],x['end'],x['accn']) for x in cash]==[(x['start'],x['end'],x['accn']) for x in profit])
            a=cash[-1]
            require(a==profit[-1] and a['accn'] and a['tag']=='Assets' and a['end']==cash[0]['end'] and D(a['end'])<=D(a['filed'])<cut and math.isfinite(a['v']) and a['v']>0)
            r.update(matched=True,quality=(c-p)/a['v'],period_end=end,latest=max(x['filed'] for x in cash+profit),accessions='|'.join(dict.fromkeys(x['accn'] for x in cash)))
        except ValueError:continue
x=pd.DataFrame(rows)
assert len(x)==8503 and not x.duplicated(['date','ticker']).any()
x['eligible']=x.prior & x.matched & ~x.duplicated(['date','cik'],keep=False)
x.sort_values(['date','ticker']).to_csv(Path(sys.argv[1])/'quality.csv',index=False)
z=x.groupby('date').agg(n=('ticker','size'),prior=('prior','sum'),matched=('matched','sum'),eligible=('eligible','sum'))
z['passes60']=z.eligible>=.6*z.n
z.to_csv(out/'coverage.csv')
print(tags,z,z.sum())
