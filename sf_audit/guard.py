"""Isolate optional data failures. No IO, market order or automatic cash credit."""
from datetime import date
from math import isfinite, fsum,sqrt
from statistics import mean,stdev
from decimal import Decimal

def positive(x):
    return type(x) in (float,int) and isfinite(x) and x>0
def effective_exits(evidence,asof):
    """Only confirmed events that were knowable and effective by the given session.
    Security IDs must be immutable issue IDs, never a recycled exchange symbol.
    Evidence is authenticated by the caller. Failed events are not defaulted to an exit.
    """
    day=date.fromisoformat(asof)
    dead=set()
    for row in evidence:
        if not isinstance(row,dict) or row.get('confirmed') is not True:continue
        if row.get('kind') not in {'cancelled','converted'}:continue
        if not row.get('id') or not row.get('source'):continue
        if date.fromisoformat(row['known_on'])<=day and date.fromisoformat(row['block_from'])<=day:
            dead.add(row['id'])
    return dead
def observed(hist,k,n=150):
    a=hist.get(k,[])
    return len(a)>=n and all(positive(v) for v in a[-n:])
def risk(hist,w,prior):
    if any(not observed(hist,k) for k in w):raise ValueError("incomplete history")
    if not w:return {'vol':0.,'vol_factor':1.,'stock_state':{}}
    r=[sum(w[t]*(hist[t][i]/hist[t][i-1]-1) for t in sorted(w)) for i in range(-21,0)]
    v=stdev(r)*sqrt(252);flags={}
    for t in w:
        x=hist[t][-1];m=mean(hist[t][-150:])
        flags[t]=.5 if x<m else (1. if x>m else prior.get(t,1.))
    return {'vol':v,'vol_factor':.5 if v>.45 else 1.,'stock_state':flags}
def evaluate_month(hist,base,previous,exits,asof,fn=risk):
    # Remaining weights are NOT re-normalized. The unassigned sleeve has zero
    # stock return for the nominal volatility calculation, not a zero security price.
    if not base or any(not positive(x) for x in base.values()) or fsum(base.values())>1.0000000001:
        raise ValueError('invalid base weights')
    gone=sorted(set(base)&exits)
    live={n:w for n,w in base.items() if n not in exits}
    missing=sorted(k for k in live if not observed(hist,k))
    baseinfo={'asof':asof,'removed':gone,'missing':missing,'vacant':fsum(base[k] for k in gone)}
    if missing:return {**baseinfo,'ready':False}
    return {**baseinfo,'ready':True,**(fn(hist,live,previous) if live else risk({},live,previous))}
def decide(hist,groups,prior,exits,asof,market_on,mode,is_month_end,held=(),fn=risk):
    """An invalid active sleeve needs replay. A bad standby never supplies a stale factor.
    Defense is independent of individual price availability, settlement is not.
    """
    if mode not in groups or type(market_on) is not bool:raise ValueError('bad mode')
    date.fromisoformat(asof)
    overlays=dict(prior)
    if is_month_end:
        overlays={k:evaluate_month(hist,b,prior.get(k,{}).get('stock_state',{}),exits,asof,fn) for k,b in groups.items()}
    pending=sorted(n for n in held if n in exits or not observed(hist,n,1))
    if not market_on:return overlays,{},pending
    current=overlays.get(mode)
    if not current or current.get('ready') is not True:
        raise ValueError('missing active month-end inputs; replay required')
    if pending:
        raise ValueError('unresolved holding: '+','.join(pending))
    target={}
    for n,w in groups[mode].items():
        if n in exits:continue
        if n not in current['stock_state']:raise ValueError('missing stock state, replay required')
        if not observed(hist,n,1):raise ValueError('missing current quote: '+n)
        target[n]=w*current['vol_factor']*current['stock_state'][n]
    return overlays,target,pending
def execution_check(order,quotes,not_trading,exits):
    """Check both sides by security. A rejected sale remains unresolved, never cash."""
    if any(type(q) not in (int,float) or not isfinite(q) for q in order.values()):raise ValueError('invalid order')
    allowed={};rejected={}
    for n,q in order.items():
        if q==0:continue
        if n in exits:rejected[n]='EXIT_RECONCILE' if q<0 else 'EXIT_REJECT'
        elif n in not_trading or not positive(quotes.get(n)):rejected[n]='UNRESOLVED_SALE' if q<0 else 'UNPRICED_BUY'
        else:allowed[n]=q
    # A sale failure invalidates the budget for any simultaneous purchases.
    if any(order[n]<0 for n in rejected):
        for n in list(allowed):
            if allowed[n]>0:rejected[n]='RECHECK_FUNDS';allowed.pop(n)
    return allowed,rejected
def claim(terms,quantity):
    """Gross non-electing entitlement. Fractions, withholding and receipt need evidence."""
    units=Decimal(str(quantity))
    if not units.is_finite() or units<=0:raise ValueError('invalid shares')
    out={a:units*Decimal(terms[b]) for a,b in [('cash_due','cash_usd'),('shares_due','ratio'),('warrants_due','warrants')]}
    if not all(x.is_finite() and x>=0 for x in out.values()):raise ValueError('invalid terms')
    if out['shares_due'] and not terms['security']:raise ValueError('missing successor')
    return {**out,'security':terms['security'],'spendable':Decimal(0)}


def aligned_history(sessions,records,asof,window=150):
    """Materialize explicit gaps against an externally certified session list.
    records are (date, immutable security ID, adjusted close, price_pass).
    Call before decide. Never drop unobserved dates, or borrow the next quote.
    """
    days=[d for d in sessions if d<=asof]
    if window<1 or len(days)<window or days[-1]!=asof or sorted(set(days))!=days:
        raise ValueError('bad calendar window')
    keys={date.fromisoformat(d).isoformat():j for j,d in enumerate(days[-window:])}
    out={};seen=set()
    for d,n,px,ok in records:
        if d not in keys:continue
        if not n or (d,n) in seen:raise ValueError('missing or repeated security key')
        seen.add((d,n))
        line=out.setdefault(n,[None]*window)
        if ok is True and positive(px):line[keys[d]]=px
    return out
