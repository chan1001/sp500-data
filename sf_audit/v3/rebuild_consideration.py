"""Rebuild historical, off-exchange short print diagnostics using FINRA archives.
Python 3.11+. Call python3 rebuild_consideration.py CACHE_DIR [RESULTS_DIR].
Reuse existing cache files only when SHA-256 matches. No broker execution data.
"""
import csv, hashlib, re, statistics, sys, urllib.request, shutil, zipfile
from collections import defaultdict
from decimal import Decimal as D
from pathlib import Path

here = Path(__file__).resolve().parent

def get_data(cache):
    cache.mkdir(parents=True, exist_ok=True)
    with (here / "manifest.csv").open() as f:
        for row in csv.DictReader(f):
            path = cache / row["local_file"]
            if not path.is_file():
                tmp = path.with_suffix(".part")
                with urllib.request.urlopen(row["url"], timeout=120) as src, tmp.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
                tmp.replace(path)
            with path.open("rb") as src:
                digest = hashlib.file_digest(src, "sha256").hexdigest()
            if digest != row["sha256"]:
                raise ValueError(f"File hash mismatch {path.name}")
            yield path

def transactions(path, symbols):
    pat = re.compile(rb"[NQ]\|(?:" + b"|".join(re.escape(s.encode()) for s in sorted(symbols)) + rb")\|20")
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            with archive.open(name) as source:
                if not source.readline().startswith(b"MarketCenter|Symbol|Date|Time|ShortType|Size|Price|LinkIndicator"):
                    raise ValueError(f"Schema change {name}")
                left = b""
                while True:
                    block = source.read(8 * 1024 * 1024)
                    data = left + (block if block else b"\n")
                    end = data.rfind(b"\n") + 1
                    left = data[end:]
                    for match in pat.finditer(data, 0, end):
                        start = match.start()
                        if start and data[start - 1] != 10:
                            continue
                        row = data[start:data.find(b"\n", match.end())].decode("ascii").split("|")
                        yield row[:7]
                    if not block:
                        break

def run(cache, out):
    out.mkdir(parents=True, exist_ok=True)
    with (here / "review_targets.csv").open() as src:
        targets = list(csv.DictReader(src))
    keys = {(r["date"].replace("-", ""), r["symbol"]) for r in targets}
    trades, daily = defaultdict(list), {}
    for path in get_data(cache):
        if path.suffix == ".txt":
            with path.open() as src:
                for row in csv.DictReader(src, delimiter="|"):
                    if row["Symbol"]:
                        daily[row["Date"], row["Symbol"]] = int(row["ShortVolume"])
        else:
            symbols = {s for d, s in keys if d.startswith(path.name[6:12])}
            for center, sym, day, tm, short_type, size, price in transactions(path, symbols):
                if (day, sym) in keys:
                    trades[day, sym].append((tm.zfill(8), center, int(size), D(price)))
    # A known symbol transition. Do not infer the absence of all trading from one reporting facility.
    if ("20130711", "S") in daily or ("20130711", "S.WD") not in daily:
        raise ValueError("Unexpected Sprint daily identity")
    rows = []
    for r in targets:
        day, sym = r["date"].replace("-", ""), r["symbol"]
        end, edge = ("13:00:00", "12:45:00") if day == "20140703" else ("16:00:00", "15:45:00")
        all_t = trades[day, sym]
        reg = [x for x in all_t if "09:30:00" <= x[0] < end]
        if not reg:
            raise ValueError(f"No reportable trade for {day} {sym}")
        last = max(x[0] for x in reg)
        final = [x for x in reg if x[0] == last]
        med = statistics.median(x[3] for x in final)
        near = [x for x in reg if x[0] >= edge]
        q15 = sum(x[2] for x in near)
        v15 = round(sum(x[2] * x[3] for x in near) / q15, 6) if q15 else ""
        qreg = sum(x[2] for x in reg if x[1] == "Q")
        qdaily = daily.get((day, r["daily_symbol"]), "")
        ref = round(D(r["panel_usd"]) * D(r["units"]), 2) if r["panel_usd"] else ""
        rows.append(dict(date=r["date"], instrument=r["instrument"], monthly_symbol=sym,
                         daily_symbol=r["daily_symbol"], last_et=last, last_second_median_usd=med,
                         last_second_n=len(final), last_second_qty=sum(x[2] for x in final),
                         low_usd=min(x[3] for x in reg), high_usd=max(x[3] for x in reg),
                         partial_session_n=len(reg), partial_session_qty=sum(x[2] for x in reg),
                         last_15m_qty=q15, last_15m_vwap_usd=v15, q_session_qty=qreg,
                         q_daily_short_volume=qdaily, reference_usd=ref,
                         median_minus_reference_usd=med-ref if ref else ""))
    for name in ("warrant_marks.csv", "recipient_checks.csv"):
        with (out / name).open("w", newline="") as f:
            writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
            writer.writeheader()
            for r in rows:
                if r["instrument"].startswith("warrant") == (name == "warrant_marks.csv"):
                    writer.writerow(r)

if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    run(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) == 3 else here)
