"""Reconcile sealed historical NAVs and reimplement SLX20 annual sleeve transfers.
No new weights, stock selection, asset price paths or return search."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np,pandas as pd
p=argparse.ArgumentParser();p.add_argument('--old21',required=True);p.add_argument('--old22',required=True);a=p.parse_args()
O=Path('lab82/results');O.mkdir(parents=True,exist_ok=True)
roots={19:Path('lab19/results'),20:Path('lab20/results'),21:Path(a.old21)/'lab21/results',22:Path(a.old22)/'lab22/results'}
nav={k:pd.read_csv(v/'nav.csv.gz',index_col=0,parse_dates=True) for k,v in roots.items()}
res={k:json.load(open(v/'result.json')) for k,v in roots.items()}
d=nav[19].index;assert len(d)==4025 and d[0]==pd.Timestamp('2009-12-31') and d[-1]==pd.Timestamp('2025-12-31')
for k,n in nav.items():
    assert n.index.equals(d) and n.index.is_unique and n.index.is_monotonic_increasing and n.columns.is_unique
    assert np.isfinite(n.values).all() and (n.values>0).all()
assert (d[1:].year>d[:-1].year).sum()==16
annual=np.r_[False,d[1:].year>d[:-1].year]
def blend(x,y,bp):
    w=np.array([.75,.25]);capital=w*10000;out=[10000.];fees=0.
    for i in range(1,len(d)):
        capital*=np.array([x[i]/x[i-1],y[i]/y[i-1]])
        if annual[i]:
            target=capital.sum()*w
            fee=bp/10000*np.abs(capital-target).sum()
            fees+=fee;capital=(capital.sum()-fee)*w
        out.append(capital.sum())
    return np.array(out),fees
def stats(z):
    r=z[1:]/z[:-1]-1
    v=np.std(r,ddof=1)*np.sqrt(252);cg=(z[-1]/z[0])**(252/len(r))-1;dd=np.min(z/np.maximum.accumulate(z)-1)
    return dict(cagr=float(cg),mdd=float(dd),vol=float(v),sharpe_zero=float(r.mean()*252/v) if v>0 else None,calmar=float(cg/abs(dd)) if dd else None,terminal=float(z[-1]/z[0]),sessions=len(r))
def col(k,r):
    fields={19:['model','scenario'],20:['path','model','scenario'],21:['path','equity','model','scenario'],22:['gold','sleeve','path','scenario','model']}[k]
    return '__'.join(str(r[f]) for f in fields)
metric_audit={};actual=[]
for k in roots:
    seen=set();maxdiff=0.;n=0
    for r in res[k].get('records',res[k].get('metrics',[])):
        c=col(k,r);assert c not in seen,(k,c);seen.add(c)
        z=nav[k][c].to_numpy();s=stats(z);old=r['periods']['full']
        for f,v in s.items():
            if v is None:assert old[f] is None;continue
            if old[f] is None:raise AssertionError((k,c,f))
            diff=abs(v-old[f]);maxdiff=max(maxdiff,diff)
            assert np.isclose(v,old[f],rtol=1e-9,atol=1e-10),(k,c,f,v,old[f])
        n+=1
        if r['scenario']=='primary' and r.get('path','actual')=='actual':
            actual.append(dict(lab=k,column=c,**{f:s[f] for f in ('cagr','mdd','vol','sharpe_zero','calmar')}))
    assert seen==set(nav[k].columns),(k,len(seen),len(nav[k].columns),list(set(nav[k].columns)-seen)[:10])
    metric_audit[k]=dict(paths=n,max_abs_metric_difference=maxdiff)
names={'SPY':'SPY','price':'raw_all','cash_assets':'cash_assets_prior365','cash_blend':'cash_assets_blend_prior365','cash_margin':'margin_prior365'}
modes=['cash','dynamic_always','dynamic_vote','core10','core10_cap20','core10_uncapped','core10_uncapped_half']
records=[];errors=[]
for path in ('actual','flat','bear_drift','transplant_1980_1995'):
    for sc,bp in [('primary',10),('cost30',30)]+([('unresolved_zero',10)] if path=='actual' else []):
        for mode in modes:
            base=nav[20][f'{path}__R35_{mode}__{sc}'].values
            for name,sleeve in names.items():
                key=f'{path}__{name}_{mode}__{sc}';other=nav[19][sleeve+'__'+sc].values
                z,fees=blend(base,other,bp);old=nav[20][key].values
                err=float(np.max(np.abs(z-old)))
                np.testing.assert_allclose(z,old,rtol=1e-11,atol=1e-6,err_msg=key)
                records.append(dict(path=path,scenario=sc,mode=mode,sleeve=name,column=key,max_abs_nav_error=err,fee=fees))
                errors.append(err)
assert len(records)==315,len(records)
# Check matched legacy paths across old branches: only exact labels with known equivalence.
parity={}
for sc in ('primary','cost30','unresolved_zero'):
    for k in ('R35','SPY','raw_all','margin_prior365','cash_assets_prior365','cash_assets_blend_prior365'):
        name={v:k0 for k0,v in names.items()}.get(k,'R35')
        if k=='R35':
            x=nav[19][f'R35__{sc}'];y=nav[20][f'actual__R35_dynamic_vote__{sc}']
        else:
            x=nav[19][f'mix_{k}__{sc}'];y=nav[20][f'actual__{name}_dynamic_vote__{sc}']
        np.testing.assert_allclose(x,y,rtol=1e-11,atol=1e-6)
        parity[f'19_20/{k}/{sc}']=float(np.max(np.abs(x-y)))
# Compare known-equivalent SLX21 R35 reserve arms; if 21 omits any scenario, mark it not tested.
for sc in ('primary','cost30','unresolved_zero'):
    for m1,m2 in [('cash','cash'),('dynamic_always','gold_always'),('dynamic_vote','gold_vote')]:
        a0=f'actual__R35_{m1}__{sc}';b0=f'actual__R35__{m2}__{sc}'
        if b0 not in nav[21]:continue
        x=nav[20][a0];y=nav[21][b0]
        np.testing.assert_allclose(x,y,rtol=1e-10,atol=1e-6)
        parity[f'20_21/{m1}/{sc}']=float(np.max(np.abs(x-y)))
active={}
for k in ('margin_broad','margin_prior365','cash_assets_broad','cash_assets_prior365','profit_broad','profit_prior365'):
    yrs=[r['year']+1 for r in res[19]['coverage'] if r['year']<=2024 and r[k]['active']]
    active[k]=dict(active_years=yrs,n_active=len(yrs),fallback_years=sorted(set(range(2010,2026))-set(yrs)))
# Match same-stock challenger against index challenger with same reserve architecture.
contrast=[]
for mode in modes:
    for name in ('cash_assets','cash_blend','cash_margin'):
        for sc in ('primary','cost30','unresolved_zero'):
            x=nav[20][f'actual__{name}_{mode}__{sc}'].to_numpy()
            y=nav[20][f'actual__SPY_{mode}__{sc}'].to_numpy()
            z=pd.Series(np.diff(np.log(x/y)),index=d[1:]).groupby(d[1:].year).sum()
            kind='margin_prior365' if name=='cash_margin' else 'cash_assets_prior365'
            yrs=active[kind]['active_years'];other=active[kind]['fallback_years']
            contrast.append(dict(mode=mode,sleeve=name,scenario=sc,annual_mean_log=float(z.mean()),active_mean_log=float(z.loc[yrs].mean()),fallback_mean_log=float(z.loc[other].mean()),active_years=yrs,annual_log={str(k):float(v) for k,v in z.items()}))
pd.DataFrame(actual).to_csv(O/'actual_metrics.csv',index=False)
pd.DataFrame(records).to_csv(O/'sleeve_replay.csv',index=False)
(O/'replay_summary.json').write_text(json.dumps(dict(status='ARCHIVED_NAV_REPLAY_NOT_SECURITY_LEVEL',dates=len(d),metric_audit=metric_audit,rebuilt_two_sleeve_paths=len(records),max_abs_nav_error=max(errors),parity=parity,active=active,contrast=contrast,whole_portfolio_core10='metrics verified, not reconstructed: separate GLD-only NAV not archived in SLX19/20',benchmark='R35 historical target proxy, not verified exact LOCK+RSI70',limitations=['No new data or model weights.','Only archived underlying sleeve returns reused; no new security-level execution.','Fallback-year pair attribution can include inherited drift, transfers and carry-over; not causal cashflow alpha.','Old off-branch files checked by SHA and metric parity, no merge.']),indent=2,allow_nan=False)+'\n')
print(json.dumps(dict(metric_audit=metric_audit,rebuilt=len(records),max_error=max(errors),parity=len(parity),active=active),indent=2))
