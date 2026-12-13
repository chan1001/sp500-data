import csv, gzip, re, pathlib, json, collections, math, hashlib
from pathlib import Path
from collections import Counter, defaultdict
out=Path('lab104/results')
out.mkdir(exist_ok=True)
D=Path('lab104/out')
def save(name,x):
 (out/name).write_text(json.dumps(x,indent=1,sort_keys=True))
def inventory():
 import subprocess
 inv={}
 for fn in subprocess.check_output(['git','ls-files'],text=True).splitlines():
  if fn.endswith(('.csv','.csv.gz','.tsv','.tsv.gz')):
   try:
    h=(gzip.open if fn.endswith('.gz') else open)(fn,'rt').readline()[:550]
    if any(t in h.lower() for t in ['name','sector','industry','issuer','sic,','company']):inv[fn]=h
   except Exception:pass
 save('inventory',inv)
inventory()
