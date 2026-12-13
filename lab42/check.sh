#!/bin/bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=tools:lab18:lab26:lab28
w=${1:?absolute working directory}
sha256sum -c lab28/frozen.sha
sha256sum -c lab32/results.sha
if [[ ! -e "$w/input/data/prices.parquet" ]]; then bash lab18/run.sh "$w" prepare; fi
python -u lab42/study.py "$w"
python lab42/audit.py
