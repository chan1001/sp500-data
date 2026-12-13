#!/bin/bash
set -euo pipefail
w=${1:?supply scratch path}
export PYTHONPATH="$PWD/lab18:$PWD/tools"
sha256sum -c lab32/inputs.sha
if [ ! -f "$w/input/data/prices.parquet" ]; then
  bash lab18/run.sh "$w" prepare
fi
python lab32/select_pilot.py
python lab32/audit.py "$w"
sha256sum -c lab32/results.sha
