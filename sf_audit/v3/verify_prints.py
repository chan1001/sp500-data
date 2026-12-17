"""Verify regular-session short-sale witnesses against original public ZIP files.

Run python verify_prints.py prints.csv ORIGINAL_ZIP_FOLDER after downloading the
distinct source URLs. Python 3.9+, standard library. No order-fill or volume
assumptions. The same execution can have several records in a short-sale file.
https://www.sec.gov/spotlight/shopilot.htm
https://www.nasdaqtrader.com/Trader.aspx?id=RegSHO
"""
from pathlib import Path
from decimal import Decimal
from hashlib import sha256
import sys, re, csv, zipfile

def read_sale(data, ticker, iso_date, market):
    """Take the first matching row in file order. Count only S rows."""
    key = ticker.split('-')[0].encode('ascii')
    if ticker not in ('Q-201103', 'PD-200703') or not iso_date.startswith('2007-'):
        raise ValueError('unexpected security or year')
    date = iso_date.replace('-', '').encode('ascii')
    pat = rb'\n' + market.encode('ascii') + rb'\|' + key + rb' *\|' + date + rb'\|[^\r\n]+'
    count = 0
    first = None
    for mo in re.finditer(pat, data):
        a = [s.strip() for s in mo.group().decode('ascii').strip().split('|')]
        t = a[3].zfill(8)
        if '09:30:00' <= t < '16:00:00' and a[4] == 'S' and int(a[5])>0 and Decimal(a[6])>0 and int(a[8])>0:
            count += 1
            if first is None:
                first = (t, str(int(a[5])), format(Decimal(a[6]),'f'))
    if first is None:
        return None
    return [ticker, iso_date, market, str(count), *first]

def verify(file, archives):
    rows = list(csv.DictReader(Path(file).open(encoding='utf-8-sig', newline='')))
    seen = set()
    if not rows:
        raise ValueError('empty file')
    for row in rows:
        key = row['ticker'], row['date']
        if key in seen:
            raise ValueError('duplicate ticker and date')
        seen.add(key)
        name = row['source'].split('/')[-1]
        if not re.fullmatch(r'(?:BSE_sh|NASDAQsh|PHLXsh)2007[01]\d\.zip',name):
            raise ValueError('unrecognized archive')
        with zipfile.ZipFile(Path(archives)/name) as z:
            data = z.read(row['member'])
        expected = read_sale(data, *key, row['market'])
        if not expected or [*expected, row['source'], row['member'], sha256(data).hexdigest()] != list(row.values()):
            raise ValueError(key)
    print('Verified ticker-days',len(seen))

if __name__ == '__main__':
    verify(*sys.argv[1:])
