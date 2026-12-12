import sys,json,shutil
from types import SimpleNamespace
from pathlib import Path
import pandas as pd,numpy as np
import engine,normalize as n
w=Path(sys.argv[1])
out=Path('lab18/results');out.mkdir(exist_ok=True)
q=dict(start='2018-01-01',end='2018-06-30',filed='2018-08-01',accn='a',tag='Operating',unit='USD',basis='same',cik='1',v=8)
p=dict(q,end='2018-03-31',v=3)
assert n.quarter(q,p,n.D('2018-08-02'))==5
for bad in [dict(q,filed='2018-08-02'),dict(q,tag='Other')]:
    try:n.quarter(bad,p,n.D('2018-08-02'))
    except ValueError:continue
    raise AssertionError('unsafe quarter')
counts=n.prepare(w)
shutil.copy(w/'ledger.json.gz',out)
args=SimpleNamespace(root=w/'input',panel=w,bridge='evidence/sl02b_frozen_state_bridge.json',targets='evidence/sl03b2_frozen_target_bridge.json',out=w/'replay',tier='broad')
engine.run(args)
def nav(d):return pd.read_csv(d/'nav.csv.gz',index_col=0)
a,b=nav(args.out),nav(w/'slx17b-broad')
pd.testing.assert_frame_equal(a,b,atol=1e-8,rtol=1e-11,check_exact=False)
summary=dict(valid=counts,shape=list(a.shape),max_abs=float((a-b).abs().max().max()))
print('REPLAY',summary)
args.panel=w/'clean';args.out=out
res=engine.run(args,engine.industry)
summary['coverage']=[[x['year'],x['covered'],x['sic_n'],x['active'],x['sic_on']] for x in res['coverage']]
summary['metrics']={x['model']:x['periods']['full'] for x in res['metrics'] if x['scenario']=='primary' and not x['model'].startswith('mix')}
summary['changed']=[c for c in a if not np.allclose(a[c],nav(out)[c],rtol=1e-11,atol=1e-8)]
(out/'summary.json').write_text(json.dumps(summary,indent=2))
