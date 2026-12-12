"""Dated identity sensitivity only. Annual rank IC; no optimized thresholds."""
import json,sys,gzip
from pathlib import Path
import numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from normalize import read,prepare,F,P
from collections import defaultdict
def run(w,out,strict=True):
    from revenue import diagnosis
    counts=prepare(w)
    counts['blocked_sample']=diagnosis()
    lookup={(r['date'],r['ticker']):r for r in read(w/'slx16b/identity_candidates.json')}
    rows=[r for i in range(8) for r in read(w/'clean'/f'slx17a-{i}/panel.json')['rows']]
    root=w/'input'
    dates,names,px,spy,m,hashes=load(root);ix={k:i for i,k in enumerate(names)}
    audit=json.loads(Path("evidence/slx15d_exit_audit_20261212.json").read_text())["result"]["rows"]
    cash=json.loads(Path("evidence/slx15d_primary_cash_terms_20261212.json").read_text())["cases"]
    verified={(e["ticker"],e["gap"]):x["cash"]/x["raw_close"] for x in cash for e in audit if e["ticker"]==x["ticker"] and e["last"]==x["last"]}
    yearrows=[]
    for y in range(2009,2025):
        g=[r for r in rows if r["year"]==y];t=pd.Timestamp(g[0]["date"]);j=dates.get_loc(t)
        ids=m[m.date==t].col_id.to_numpy(int);p0=px[j-252:j+1,ids];ok=np.isfinite(p0).all(axis=0);assert set(names[i] for i in ids[ok])=={r["ticker"] for r in g}
        for r in g:
            i=ix[r["ticker"]];r["mom"]=float(px[j,i]/px[j-252,i]-1);r["vol"]=float(np.std(np.diff(np.log(px[j-252:j+1,i])),ddof=1));r["returns"]={}
            for h in (12,):
                end=dates.searchsorted((t.to_period("M")+h).end_time,side="right")-1
                assert end>j+1 and dates[end].to_period("M")==t.to_period("M")+h
                v=px[j+1:end+1,i]
                if not np.isfinite(v[0]):base=stress=0.
                else:
                    gap=np.flatnonzero(~np.isfinite(v))
                    if len(gap):
                        k=int(gap[0]);mult=verified.get((r["ticker"],str(dates[j+1+k].date())))
                        base=float(v[k-1]/v[0]-1) if mult is None else float(v[k-1]/v[0]*mult-1)
                        stress=-1. if mult is None else base
                    else:base=stress=float(v[-1]/v[0]-1)
                r["returns"][h]={"last_mark":base,"unresolved_zero":stress}

        groups=defaultdict(list);seen=set()
        for r in sorted(g,key=lambda x:x['ticker']):
            u=lookup[r['date'],r['ticker']]
            if strict and not (u['figi'] and u['dated'] and u['dated']==u['cik'] and u['observed'] and max(str(x)[:10] for x in u['observed'])<r['date']):continue
            if not r.get('sic_record') or any(r['change'][k] is None for k in (F,P)) or u['cik'] in seen:continue
            seen.add(u['cik']);groups[r['sic_record'][1][:2]].append(r)
        pool=sum([v for v in groups.values() if len(v)>=5],[])
        rec=dict(year=y,n=len(pool),before_group_min=len(seen))
        if len(pool)>=20:
            for k in (F,P):
                s=pd.Series([r['change'][k] for r in pool])
                sec=pd.Series([r['sic_record'][1][:2] for r in pool])
                for sc in ('last_mark','unresolved_zero'):
                    ret=pd.Series([r['returns'][12][sc] for r in pool]).rank()
                    for name,val in [('global',s),('relative',(s.groupby(sec).rank()-1)/(sec.groupby(sec).transform('size')-1))]:
                        if val.std() and ret.std():rec[k+'_'+name+'_'+sc]=float(val.rank().corr(ret))
        yearrows.append(rec)
    cases=[]
    for e in audit:
        matches=[x for x in cash if x['ticker']==e['ticker'] and x['last']==e['last']]
        if matches:
            assert len(matches)==1 and matches[0]['url'] and abs(float(matches[0]['raw_close'])-float(e['raw_close']))<0.001
        cases.append([e['ticker'],e['gap'],matches[0]['url'] if matches else 'UNVERIFIED'])
    df=pd.DataFrame(yearrows)
    summary=dict(counts=counts,rows=yearrows,mean_ic=df.iloc[:,3:].mean().to_dict(),events=cases)
    (out/('dated.json' if strict else 'broad_ic.json')).write_text(json.dumps(summary,indent=2,allow_nan=False))
if __name__=='__main__':
    for strict in (True,False):run(Path(sys.argv[1]),Path('lab18'),strict)
