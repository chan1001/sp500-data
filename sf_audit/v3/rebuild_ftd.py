"""Reproduce historical price checks from one pinned mirror of SEC FTD data.
Run with Python 3.11+, rebuild_ftd.py CACHE_DIR [RESULTS_DIR]. 1.505 GB download.
These references are available well after the date. Never use as trading inputs.
"""
import csv
import hashlib
import shutil
import sys
import urllib.request
from decimal import Decimal as D
from pathlib import Path

BASE = Path(__file__).resolve().parent
FILE = "sec-fails-to-deliver.csv"
URL = ("https://huggingface.co/datasets/XOOMAR/sec-fails-to-deliver/resolve/"
       "5d3233b081f371059dfc8238ccaab5d5c7726aa9/" + FILE)
SHA256 = "93452fc782edc6378d0ed02ee5d7660b3f2ca4bad4712c4ec451841a13755783"
SEC = "https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data"
# Each (symbol, instrument) identifies one economic security for this date window.
IDS = {"KMI_common": "49456B101", "warrant_when_issued": "49456B119",
       "warrant_regular": "49456B119", "Sprint_old": "852061100",
       "Sprint_new_when_distributed": "85207U105", "Sprint_new": "85207U105",
       "Actavis_plc": "G0083B108", "Allergan_Inc_old": "018490102"}
EXTRA = [
    ("2010-04-29", "BHI", "057224107", "51.42"),
    ("2011-12-12", "AGL", "001204106", "39.76"),
    ("2011-12-13", "AGL", "001204106", ""),
    ("2011-12-14", "AGL", "001204106", ""),
    ("2011-12-15", "AGL", "001204106", ""),
    ("2011-12-16", "GAS", "001204106", ""),
    ("2012-04-02", "ESRX", "30219G108", "55.50"),
    ("2012-04-03", "ESRX", "30219G108", ""),
    ("2012-04-04", "ESRX", "30219G108", ""),
    ("2013-05-07", "AET", "00817Y108", "59.07"),
    ("2013-07-09", "S", "852061100", "7.06"),
]

def prepare(cache):
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / FILE
    if not path.is_file():
        tmp = path.with_suffix(".partial")
        with urllib.request.urlopen(URL, timeout=360) as src, tmp.open("wb") as dst:
            shutil.copyfileobj(src, dst)
        tmp.replace(path)
    with path.open("rb") as src:
        if hashlib.file_digest(src, "sha256").hexdigest() != SHA256:
            raise ValueError("FTD mirror digest mismatch")
    return path

def run(cache, out):
    targets = list(EXTRA)
    with (BASE / "review_targets.csv").open() as stream:
        for r in csv.DictReader(stream):
            key = r["instrument"]
            if key in IDS:
                targets.append((r["date"], r["daily_symbol"], IDS[key], r["panel_usd"]))
    keys = {(d.encode(), c.encode()) for d, s, c, x in targets}
    rows, next_day = {}, {}
    current, previous = None, None
    last = max(d for d, _ in keys)
    with prepare(cache).open("rb") as src:
        if src.readline().strip() != b"settlement_date,cusip,symbol,quantity,description,price":
            raise ValueError("Unexpected headers")
        for line in src:
            if line[:10] != current:
                previous, current = current, line[:10]
                if previous is not None:
                    if previous > last:
                        break
                    if current <= previous:
                        raise ValueError("Unsorted settlement dates")
                    next_day[previous] = current
            key = previous, line[11:20]
            if key in keys:
                if key in rows:
                    raise ValueError(f"Duplicate CUSIP and date {key}")
                rows[key] = next(csv.reader([line.decode("utf-8")]))
    out.mkdir(parents=True, exist_ok=True)
    with (out / "ftd_checks.csv").open("w", newline="") as dst:
        w = csv.writer(dst, lineterminator="\n")
        w.writerow(["price_date", "symbol_at_price_date", "cusip", "next_settlement",
                    "ftd_symbol", "raw_prior_price", "prior_close_reference_usd",
                    "target_usd", "comparison", "tradable_credit"])
        for day, symbol, cusip, ref in sorted(targets):
            key = day.encode(), cusip.encode()
            nxt = next_day[key[0]].decode()
            row = rows.get(key)
            label, raw, price, status = "", "", "", "NO_ROW"
            if row:
                settlement, code, label, _, _, raw = row
                if settlement != nxt or code != cusip:
                    raise ValueError(row)
                if raw in ("", ".") or D(raw) <= D("0.01"):
                    status = "REJECT_MISSING_OR_PENNY"
                elif label not in (symbol, "KMIWS" if symbol.startswith("KMI.WS") else symbol,
                                   "S" if symbol == "S.WD" else symbol):
                    status = "REJECT_SYMBOL"
                else:
                    price = D(raw).quantize(D("0.01"))
                    status = "REFERENCE_ONLY" if not ref else "MATCH" if price == D(ref) else "REVIEW"
            w.writerow([day, symbol, cusip, nxt, label, raw, price, ref, status, "False"])

if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    run(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) == 3 else BASE)
