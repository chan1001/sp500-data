"""Corporate action reference for documented old issues. Contract amounts, never automatic fills."""
from pathlib import Path
from dataclasses import dataclass, asdict
from datetime import date
from decimal import Decimal as D, localcontext
import csv
HERE=Path(__file__).resolve().parent
def read(p):
    with p.open(encoding='utf-8',newline='') as f:
        return list(csv.DictReader(f))
@dataclass(frozen=True)
class Terms:
    old_id:str
    ticker:str
    first_block:str
    event:str
    cash_usd:D
    stock_label:str
    units:D
    warrant_units:D
    separate_cash_usd:D
    cvr_units:D
    max_per_cvr_usd:D
    treatment:str
    terms_source:str
    block_source:str

def assemble():
    base=read(HERE.parent/'events.csv')
    add=read(HERE/'entitlements.csv')
    prev={r['ticker']:r for r in base}
    gap={r['ticker']:r for r in read(HERE.parent/'results/missing_audit.csv') if r['event_class']=='CORPORATE_EXIT'}
    assert len(base)==len(prev)==25 and len(add)==len(gap)==78
    assert set(gap)=={t['ticker'] for t in add} and len(set(prev)&set(gap))==5
    cuts=read(HERE.parent/'identity_rules.csv')
    rows=[]
    for t in add+base:
        sym=t['ticker']
        inc='first_block' in t
        if not inc and sym in gap:continue
        b=t['first_block'] if inc else t['block_from']
        date.fromisoformat(b)
        if inc and sym in prev:
            o=prev[sym]
            assert o['block_from']==b and t['stock_label']==o['security'].removeprefix('new ')
            assert all(D(t[k])==D(o[k]) for k in ('cash_usd','ratio')) and D(o['warrants'])==0
        history=[c['start'] for c in cuts if c['ticker']==sym and c['start']<b]
        old=sym+('@'+max(history) if history else '')
        kind='NEW_SECURITY_SAME_TICKER' if sym=='S-202004' else 'OLD_SECURITY_END'
        d=lambda k:D(t.get(k,'0'))
        label=t.get('stock_label',t.get('security',''))
        comment=t['notes'] if inc else t['terms']
        if inc and sym in prev:comment=(comment+' '+prev[sym]['terms']).strip()
        row=Terms(old,sym,b,kind,d('cash_usd'),label,d('ratio'),d('warrants'),d('separate_cash_usd'),
             d('cvr_units'),d('cvr_cap_usd'),comment,t['terms_url'] if inc else t['source'],t['exit_url'] if inc else t['source'])
        assert all(x.is_finite() and x>=0 for x in asdict(row).values() if isinstance(x,D))
        assert row.cash_usd or row.units
        assert bool(row.stock_label)==bool(row.units)
        assert row.terms_source.startswith('http') and row.block_source.startswith('http')
        rows.append(row)
    assert len(rows)==len(set(r.old_id for r in rows))==98
    return {t.old_id:t for t in sorted(rows,key=lambda t:(t.first_block,t.old_id))}
BOOK=assemble()

def rights(old_id,old_units,asof):
    """Return unrounded gross rights for an eligible long holder, on/after the first blocked day.
    The caller supplies event-date units, not split-normalized shares. Do not post this preview twice.
    Unknown, suspended or successor issues cannot be settled with these terms.
    """
    t=BOOK[old_id]
    if date.fromisoformat(str(asof))<date.fromisoformat(t.first_block):raise ValueError('before old issue ended')
    q=D(str(old_units))
    if not q.is_finite() or q<=0 or q.adjusted()>18 or q.as_tuple().exponent < -12:raise ValueError('invalid shares')
    with localcontext() as c:
        c.prec=52
        units=q*t.units
        return dict(event_key=(t.old_id,t.first_block),old_units=q,
             base_receivable_usd=q*t.cash_usd,security=t.stock_label,units=units,
             fractional_part_for_review=units-int(units),warrants=q*t.warrant_units,
             cvr_count=q*t.cvr_units,cvr_max_total_only=q*t.cvr_units*t.max_per_cvr_usd,
             separate_payment_check_only=q*t.separate_cash_usd,remarks=t.treatment,
             cash_available_added=D(0),shares_available_added=D(0),receipt_confirmed=False)

def export(dest):
    with dest.open('w',newline='',encoding='utf-8') as f:
        out=csv.DictWriter(f,fieldnames=list(Terms.__annotations__),lineterminator='\n')
        out.writeheader()
        for row in BOOK.values():out.writerow(asdict(row))
if __name__=='__main__':
    export(HERE/'evidence/ledger.csv')
    print(len(BOOK),'events reconciled')
