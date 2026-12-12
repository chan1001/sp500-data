#!/bin/bash
set -euo pipefail
w=${1:?supply an absolute scratch directory}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH="$PWD/tools:$PWD/lab18"
for f in lab*/results.sha; do sha256sum -c "$f"; done
bash lab18/run.sh "$w" prepare
python lab28/history.py "$w"
python lab28/assets.py "$w"
python lab28/quality.py "$w"
python lab28/register.py
python lab28/test_family.py
sha256sum -c lab28/frozen.sha
if [[ ${2:-} == replay ]]; then
  t=$(mktemp -d)
  mkdir "$t/lab18"
  cp lab18/*.py "$t/lab18/"
  ln -s "$PWD/lab18/v1" "$t/lab18/v1"
  ln -s "$PWD/evidence" "$t/evidence"
  (cd "$t"; python lab18/accept.py "$w")
  python - "$t" <<'PY'
import sys,pandas as pd
a,b=[pd.read_csv(p+'/lab18/results/nav.csv.gz',index_col=0) for p in ['.',sys.argv[1]]]
pd.testing.assert_frame_equal(a,b,atol=1e-8,rtol=1e-11,check_exact=False)
print('clean',a.shape,(a-b).abs().max().max())
PY
fi
