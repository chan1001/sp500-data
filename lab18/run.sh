#!/usr/bin/env bash
# From repository root. Reuse verified files in an isolated work tree.
set -euo pipefail
RUNNER_TEMP="${1:-$(mktemp -d)}"
export RUNNER_TEMP
echo "work=$RUNNER_TEMP"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH="$PWD/tools"
mkdir -p "$RUNNER_TEMP/input" "$RUNNER_TEMP/results"
sha256sum -c lab18/v1/sic.sha
sha256sum -c lab18/v1/price.sha

if [ ! -f "$RUNNER_TEMP/input/sp500-pqm-research.zip" ]; then
  cat lab18/v1/price/part* > "$RUNNER_TEMP/input/sp500-pqm-research.zip"
fi
(cd "$RUNNER_TEMP/input" && echo "b47ce438a4c1c2a2876f6292a71aefadaa2dcbd26b839595a7bc6b7565e2eb1a  sp500-pqm-research.zip" | sha256sum -c -)
python tools/pqm_mirror_unpack.py "$RUNNER_TEMP/input/sp500-pqm-research.zip" "$RUNNER_TEMP/input" "$RUNNER_TEMP/results"

python lab18/test_revenue.py
case "${2:-prepare}" in
  prepare) python lab18/normalize.py "$RUNNER_TEMP" ;;
  replay) python lab18/accept.py "$RUNNER_TEMP" ;;
  dated) python lab18/dated.py "$RUNNER_TEMP" ;;
  *) exit 2 ;;
esac
