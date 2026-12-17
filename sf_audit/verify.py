"""Deterministic checks on the public regression results."""
from pathlib import Path
import pandas as pd,numpy as np
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
def verify():
    f=ROOT/'checks';o=ROOT/'results'
    g=pd.read_csv(f/'settled_grid.csv')
    assert len(g)==36 and not g.duplicated(['anchor','model']).any()
    assert not pd.read_csv(f/'grid_errors.csv').shape[0]
    assert g.invalid_legs.sum()==0 and g.target_legs.sum()>20000
    notes=pd.read_csv(f/'settlements.csv')
    a=notes.query('action=="receivable"')
    b=notes.query('action=="scenario_receipt"')
    assert len(a)==len(b)==g.claims.sum()
    assert (a.date<a.date_ref).all()
    assert len(notes.query('action=="rejected_leg"'))==g.rejects.sum()
    assert not (notes.action=='old_proxy').any()
    assert len(a.merge(b,left_on=['anchor','model','ticker','date_ref'],right_on=['anchor','model','ticker','date'],validate='one_to_one'))==len(a)
    x=pd.read_csv(o/'metrics.csv').query('case=="scenario" and lag==2 and warrant==1.91').set_index('model')
    for row in g.query('anchor==12').itertuples():
        assert abs(row.scenario_cagr-x.at[row.model,'cagr_pct'])<1e-8
        assert abs(row.scenario_dd-x.at[row.model,'maxdd_pct'])<1e-8
    check=pd.read_csv(o/'checks.csv')
    assert len(check)==504 and check.ready.all() and check.old_failure.sum()==90
    alle=pd.read_csv(o/'missing_audit.csv')
    assert len(alle)==148 and alle.source.notna().all()
    assert len(pd.read_csv(o/'blocked_dates.csv'))==177
    assert len(pd.read_csv(f/'years.csv'))==27
    ref=g.pivot(index='anchor',columns='model',values='scenario_cagr')
    print('PASS 36 paths',g[['target_legs','claims','rejects','invalid_legs']].sum().to_dict(),'SF below NVRED',int((ref.SF<ref.NVRED).sum()))
    print('ROLLUP',a.groupby('ticker').size().to_dict(),notes.query('action=="rejected_leg"').groupby('ticker').size().to_dict())
    print('CLASSIFICATION',alle.event_class.value_counts().to_dict())
    print('RAW',pd.read_csv(f/'years.csv').sum().to_dict())
    print('VOL',pd.read_csv(o/'volume_review.csv').groupby('ticker').size().to_dict())
    print('RANK',pd.read_csv(o/'rank_exclusions.csv').query('assessment=="HISTORY_OR_IDENTITY_REVIEW"').groupby('ticker').size().to_dict())
if __name__=='__main__':verify()
