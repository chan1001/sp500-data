"""Post-replay evidence on ordinary stocks, including disposals and nonmember dates.
Full targets include reweights even if a weight did not change. No volume-based trading rule.
"""
from sector_replay import mappings,install,r,E,metrics
from panel import FRESH,digest
from pathlib import Path
import sys,duckdb,pandas as pd
def run(db,raw,panel):
    if digest(raw)!=FRESH:raise ValueError('raw snapshot')
    install(db,mappings()[0])
    expected=pd.read_csv(E/'replay.csv').set_index(['anchor','model'])
    rows=[]
    for m,mod in expected.index:
        v,notes,signals,pos,_=r.replay(mod,'scenario',anchor_month=m)
        ref=expected.loc[(m,mod)]
        assert abs(metrics(v)[0]-ref.cagr)<1e-9
        full={s[1]:set(filter(None,s[-1].split(','))) for s in signals if s[5]}
        claims={(k[0],k[1]) for k in notes if k[2]=='receivable'}
        assert len(claims)==ref.claims
        last=set()
        targets=0
        for x in pos:
            d=x[0]
            held=set(filter(None,x[-1].split(',')))
            assert held==full.get(d,last-{n for n in last if (d,n) in claims})
            for n in sorted(held|last):
                if (d,n) in claims:
                    assert n in last and n not in held
                    continue
                target=d in full and n in held
                removed=n not in held
                assert not removed or d in full
                targets+=int(target)
                rows.append((m,mod,d,n,n in held,target,removed))
            last=held
        assert targets==ref.target_legs
    x=pd.DataFrame(rows,columns='anchor model date ticker held target sale'.split())
    assert not x.duplicated(['anchor','model','date','ticker']).any()
    x.date=pd.to_datetime(x.date)
    with duckdb.connect() as c:
        c.execute("set threads=3")
        c.register('legs',x)
        c.read_parquet(str(panel)).create_view('p')
        c.read_parquet(str(raw)).create_view('a')
        c.execute("""create temp table z as
        select l.*,a.volume,a.close,p.price_pass,p.return_review,
        case when a.volume>0 then 'vendor'
            when p.volume_evidence='TRF_PARTIAL_PRINT' then 'partial'
            when p.volume_evidence='VOLUME_UNKNOWN' then 'unknown'
            else 'check' end category
        from legs l left join a using(date,ticker) left join p using(date,ticker)""")
        assert c.sql("""select count(*),countif(close is null or close<=0 or not isfinite(close)),
          countif(price_pass=false),countif(category='check') from z""").fetchone()==(len(x),0,0,0)
        a=c.sql("""select anchor,model,countif(held) as held,
          countif(held and category='vendor') as held_positive,
          countif(held and category='partial') as held_partial,
          countif(held and category='unknown') as held_unknown,
          countif(held and price_pass is null) as held_outside,
          countif(target) as targets,countif(sale) as disposals,
          countif((target or sale) and category='vendor') as legs_positive,
          countif((target or sale) and category='partial') as legs_partial,
          countif((target or sale) and category='unknown') as legs_unknown,
          countif((target or sale) and price_pass is null) as legs_outside,
          countif((target or sale) and return_review) as legs_review
          from z group by 1,2 order by 1,2""").df()
        b=c.sql("""select date,ticker,category,countif(target) as targets,countif(sale) as disposals,
          countif(anchor=12 and model='SF') as dec_sf from z
          where (target or sale) and category!='vendor' group by 1,2,3 order by 1,2""").df()
        assert len(a)==36 and (a.held==a.held_positive+a.held_partial+a.held_unknown).all()
        assert (a.targets+a.disposals==a.legs_positive+a.legs_partial+a.legs_unknown).all()
        assert a.targets.sum()==21281 and a.held.sum()==530713
        for col in a.columns:
            if col!='model':a[col]=a[col].astype(int)
        for col in b.columns[3:]:b[col]=b[col].astype(int)
        a.to_csv(E/'coverage.csv',index=False)
        b.to_csv(E/'volume_checks.csv',index=False)
        print(a.tail(3).to_string(index=False))
        print(a.drop(columns=['anchor','model']).sum())
        print(b.groupby(['category','ticker']).size())
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
