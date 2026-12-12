# SLX-18 → Chat | 2026-12-12
Branch research/pqm-signal-lab-slx18-20261212 in chan1001/sp500-data, based on SLX17 aabc7e5. Research only. Never merge into production. No scheduler dependency.

## Offline use
Python 3.11, pip install duckdb==1.4.3 numpy==2.2.6 pandas==2.2.3. From repository root:
```sh
sha256sum -c lab18/results.sha
bash lab18/run.sh /tmp/slx18 prepare
# Only if regression or IC needs refreshing, in a disposable checkout
bash lab18/run.sh /tmp/slx18 replay
bash lab18/run.sh /tmp/slx18 dated
```
Chat via GitHub: read lab18/results/summary.json, lab18/{dated,broad_ic}.json first. For new experiments fork this branch, copy .github/workflows/slx18ic.yml under a NEW name, change push branch/path to the new file and destination ref, use prepare instead of dated, run PYTHONPATH=tools:lab18 python your_script.py and commit only new evidence. No original artifact downloads. Use engine.run(args,selector,scenarios) as in accept.py, args.panel=/tmp/slx18/clean (adjust for runner), keep SPY/raw_matched keys and primary scenario. Allocation via SLX16, risk via SLX07, 75/25 sleeves via SLX17B. New signals require separate PIT admission.

## Frozen v1
lab18/v1/manifest.json binds 11 original ZIPs to run, commit and SHA256 (49003150668, 49003553726, 49004088826). Includes candidate IDs, factor inputs, accepted evidence and both original NAVs. price/ reassembles pqm-research-current/sp500-pqm-research.zip (SHA pinned in run.sh); sic.json.gz contains Q4 filing metadata, mirror URLs and source hashes. For updates create v2 alongside v1, reuse unchanged blobs, pin new run IDs/digests in a new manifest, retarget normalize.V and run.sh in a fork, rerun tests and compare. Do not replay one-off vault/inputs jobs. No full Companyfacts cache for rejected values.

## Acceptance and boundaries
Archive jobs 49006470658, 49006567802. First verify 49006736703 passed calculations but ignored output path. Seal 49006884763 committed results before a later variable collision in dated.py. Fixed in 2c71c9c. Successful 49007052629 verified saved hashes, restored inputs and ran revenue tests and both IC panels. results/summary.json: original broad NAV 4025 x 63, max absolute error 0. Clean rerun changed 24 series. results/result.json + nav.csv.gz include costs 10/30 bp and unknown exit zero stress. ledger.json.gz columns date,ticker,CIK,level,SIC tuple,exclusions.
- 8503 anchors. Recheck filing < formation, duration, alignment, same tags and flow arithmetic. 4368 cash margin and 6300 profit changes valid individually; 36/37 rejected. Quarter helper tested, no comprehensive standalone quarterly rebuild. revenue.py requires reviewed overlap. No actual cross-tag additions. SLX17E 12/12 examples quarantined. 2018 common pool 101, SPY fallback. Do not equate absent with zero.
- SIC mirror 7981 matches, three accession spot checks only. Two-digit groups >=5. SIC portfolio never active at 60%. Broad cash and profit arms active only 2020–24 formations within replay. All in sample. broad_ic.json 15 annual 12m rank IC means global → within SIC: cash .0203 → .0187, profit -.0026 → -.0062. No demonstrated gain.
- SLX16B ±92-day observations and later event links are retrospective. dated.json requires all listed dates strictly earlier and agreeing mapped CIK plus FIGI, financial and SIC coverage. Zero eligible, no strict IC. Financial filing cutoff does not certify identity PIT. 17 prior exit cases, 6 linked cash terms and 11 unresolved; no inferred stock swaps or spin-offs.
- SLX19 first recover individual dated observations before formation and verify identity chain, then target 2018 missing filings. Only then revisit independent alpha, momentum, multi-sleeve and gold. Never change production.
