#!/bin/bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH=tools:lab18:lab28
work=${1:?absolute work directory}
sha256sum -c lab28/frozen.sha
sha256sum -c lab32/results.sha
sha256sum -c lab62/inputs.sha
if [ ! -e "$work/input/data/prices.parquet" ]; then bash lab18/run.sh "$work" prepare; fi
for job in identity controls audit market diagnose;do python -u "lab62/$job.py" "$work"; done
sha256sum -c lab28/frozen.sha
