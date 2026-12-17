"""Frozen signal and fee rules. Differentiate security eligibility and dated groups.
Run in a fresh process. The imported baseline uses module state and is not thread safe.
"""
from pathlib import Path
from functools import lru_cache
import argparse
import numpy as np,pandas as pd
from rankings import get,r,HERE
from classify import KNOWN
from ledger import BOOK
E=HERE/'evidence'
def mappings():
    x=pd.read_csv(E/'groups.csv',keep_default_na=False)
    assert set(x.sector)<=set(KNOWN) and (x.known_by<=x.date).all()
    assert x.date.nunique()==252 and not x.duplicated(['date','ticker']).any()
    books={};rows=[]
    for d,g in x.groupby('date'):
        assert list(g['rank'])==list(range(1,len(g)+1))
        prior=r.anchor.loc[d]
        top=g.ticker.tolist()[:6]
        assert top==prior.top6.split(',')
        picks=g.drop_duplicates('sector').ticker.tolist()[:3]
        assert len(picks)==3
        src=g.set_index('ticker').source.to_dict()
        proxy=','.join(n for n in g.ticker if src[n]=='SIC_PROXY')
        rows.append([d,prior.top6,prior.b3,','.join(picks),prior.b3!=','.join(picks),proxy,any(src[k]=='SIC_PROXY' for k in picks)])
        books[d]=(list(dict.fromkeys(top+picks)),g.set_index('ticker').sector.to_dict())
    return books,pd.DataFrame(rows,columns='date top6 old_b3 new_b3 changed proxies proxy_in_b3'.split())
def install(db,books):
    top,hist,D,N,P,masked=get(db)
    pd.testing.assert_frame_equal(pd.read_csv(E/'leaders.csv'),top,check_exact=False,atol=1e-11)
    assert list(r.D0)==list(D)
    r.names=N;r.ix={n:i for i,n in enumerate(N)}
    r.D=D;r.A=P;r.A_original=P;r.A_filtered=masked;r.ranks=hist
    r.G=r.z['gold']
    assert np.array_equal(P[:,r.ix['SPY']],r.S[:len(D)])
    r.prices.update(pd.read_csv(r.F/'mrk.csv').set_index(['ticker','date']).close.to_dict())
    def at(t):
        seq,sectors=books[r.ds[t]]
        # Keep the sector decision fixed for the lifetime of this formation.
        # Re-entry may reorder the top six but never fetch a future classification.
        r.sec=sectors
        return [r.ix[n] for n in seq]
    # Apply the union of the gap list and the original deal book, including nonmember holds.
    # Absence of a requested settlement quote must stop a run rather than imply a zero price.
    gates={x.ticker:x.first_block for x in BOOK.values()}
    assert len(gates)==98
    def ended(k,t,split=True):
        ticker=N[k]
        return ticker in gates and (split or ticker!='S-202004') and r.ds[t]>=gates[ticker]
    r.closed=ended
    r.annual_list=at
    r.rsi=lru_cache(maxsize=None)(r.rsi)
def metrics(nav):
    return [100*(nav.iloc[-1]**.05-1),100*(nav/nav.cummax()-1).min()]
def check(nav,notes,s,p,c,m,model):
    assert len(nav)==len(p)+1 and nav.index[-1]==pd.Timestamp('2025-12-31')
    assert (nav>0).all() and np.isfinite(nav).all()
    assert all(z[2] not in ['quarantine','old_proxy'] for z in notes)
    assert all(abs(sum(z[2:6])-1)<1e-8 for z in p)
    legs=0
    for row in s:
        if row[5]:
            t=r.D.get_loc(row[1])
            for n in filter(None,row[-1].split(',')):
                k=r.ix[n];legs+=1
                assert not r.closed(k,t) and np.isfinite(r.A[t,k]) and r.A[t,k]>0
    # Both primary and reserve baskets must identify every invalid history as a known closure.
    n_active=0
    for d,slot,on,lock,active,names,missing,vol in c:
        idx=r.D.get_loc(d)
        assert all(r.closed(r.ix[x],idx) for x in filter(None,missing.split(',')))
        n_active+=active
    assert len(c)==2*n_active==480
    for j,z in enumerate(p,r.start+1):
        assert z[0]==r.ds[j]
        for n in filter(None,z[-1].split(',')):
            k=r.ix[n]
            assert not r.closed(k,j) and np.isfinite(r.A[j,k])
    return [m,model,*metrics(nav),legs,sum(z[2]=='receivable' for z in notes),
       sum(z[2]=='rejected_leg' for z in notes),sum(z[2]=='quarantine' for z in notes)]
def run(db,private=None):
    books,book=mappings()
    book.to_csv(E/'basket_changes.csv',index=False)
    print('SECTOR',book.changed.sum(),book[book.changed&(book.date.str[5:7]=='12')].to_string(index=False))
    install(db,books)
    previous=pd.read_csv(r.F/'settled_grid.csv')
    rows=[];ann=[];basket_rows=[];notes=[];exposure=[];crossed=[];runs=[]
    def keys(f):return set(zip(f.date,f.ticker))
    sets={'STOOQ':keys(pd.read_csv(E/'stooq_flags.csv')),'AV':keys(pd.read_csv(E/'av_recheck.csv'))}
    if private:
        z=pd.read_csv(private/'all_flags.csv')
        sets['AP']=keys(z[z.err>100])
    flagged=set.union(*sets.values())
    for m in range(1,13):
        for name in ('base','NVRED','SF'):
            v,n,s,p,c=r.replay(name,'scenario',anchor_month=m)
            rows.append(check(v,n,s,p,c,m,name))
            basket_rows.append([m,name,len(c),sum(bool(z[6]) for z in c),sum(bool(z[6]) and bool(z[4]) for z in c)])
            notes.extend([[m,name]+z for z in n])
            last=[]
            for row in p:
                for stock in last:
                    key=(row[0],stock)
                    if key in flagged:
                        for tag,u in sets.items():
                            if key in u:crossed.append([m,name,*key,tag])
                last=row[-1].split(',') if row[-1] else []
                if private:
                    exposure.extend([[m,name,row[0],n] for n in last])
            if m==12:
                ret=v.groupby(v.index.year).last().pct_change().dropna()
                ann.extend([[name,k,y] for k,y in ret.items()])
                for lag in [1,2,5]:
                    for case in (['scenario','park'] if lag==2 else ['scenario']):
                        trial=r.replay(name,case,lag=lag,anchor_month=12)[0] if (lag,case)!=(2,'scenario') else v
                        runs.append([name,case,lag,*metrics(trial)])
            print('result',rows[-1],flush=True)
    pd.DataFrame(basket_rows,columns='anchor model checks with_closed_history selected_with_closed_history'.split()).to_csv(E/'basket_audit.csv',index=False)
    a=pd.DataFrame(rows,columns='anchor model cagr max_drawdown target_legs claims rejects quarantines'.split())
    b=previous[['anchor','model','scenario_cagr','scenario_dd']].merge(a,validate='one_to_one',on=['anchor','model'])
    b['delta_cagr_pp']=b.cagr-b.scenario_cagr
    b.to_csv(E/'replay.csv',index=False)
    pd.DataFrame(ann,columns=['model','year','return']).to_csv(E/'annual.csv',index=False)
    pd.DataFrame(runs,columns='model case lag cagr max_drawdown'.split()).to_csv(E/'settlement_tests.csv',index=False)
    pd.DataFrame(notes,columns='anchor model date ticker action weight prior_close mark date_ref'.split()).to_csv(E/'actions.csv',index=False)
    q=pd.DataFrame(crossed,columns='anchor model date ticker source'.split())
    q[q.source!='AP'].to_csv(E/'held_flags.csv',index=False)
    if private:
        q[q.source=='AP'].to_csv(private/'ap_hits.csv',index=False)
        pd.DataFrame(exposure,columns='anchor model date ticker'.split()).to_csv(private/'positions.csv.gz',index=False)
    print(b.tail(3).to_string(index=False))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('db',type=Path)
    p.add_argument('--private',type=Path)
    a=p.parse_args();run(a.db,a.private)
