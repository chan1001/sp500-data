"""Run with Python 3.11+. Local validation, no network."""
from pathlib import Path
from datetime import date
from decimal import Decimal
import csv,hashlib
root=Path(__file__).resolve().parent
def rows(f):
    with (root/f).open(encoding='utf8') as src:return list(csv.DictReader(src))
def check(flag,msg):
    if not flag:raise ValueError(msg)
def run():
    e=rows('additional_boundaries.csv');w=rows('regular_way.csv');d=rows('cash_corrections.csv')
    check(len(e)==len({x['ticker'] for x in e})==354,'boundary keys')
    for x in e:
        date.fromisoformat(x['first_block'])
        check(x['auto_credit']=='False' and 'http' in x['terms_source'],x['ticker'])
        check(x['terms_level']!='BASE_TERMS_RECORDED' or
              (Decimal(x['cash_usd'])>=0 and Decimal(x['stock_units'])>=0 and
               (Decimal(x['cash_usd'])>0 or Decimal(x['stock_units'])>0)),x['ticker'])
    check(len(d)==len({(x['ticker'],x['date']) for x in d})==14,'distribution keys')
    for x in d:
        date.fromisoformat(x['date'])
        check(Decimal(x['remove_usd'])>0 and 'http' in x['evidence_url'],'cash')
    check(len(w)==len({x['ticker'] for x in w})==44,'regular-way keys')
    for x in w:
        date.fromisoformat(x['regular_start']);check('http' in x['proof_url'],'regular-way source')
    for line in (root/'SHA256SUMS').read_text().splitlines():
        expected,name=line.split('  ',1)
        check(Path(name).name==name and hashlib.sha256((root/name).read_bytes()).hexdigest()==expected,name)
    print('PASS',len(e),'additional security boundaries,',len(d),'dividend exceptions,',len(w),'regular-way checks')
if __name__=='__main__':run()
