# PQM DuckDB read-only audit
Not a replacement for build_db.py. Never deletes or rebuilds the database.
Candidate dependency: duckdb==1.4.3; verify in CI. Run:
```
python -m pip install duckdb==1.4.3
python tools/pqm_duckdb_audit.py --selftest
python tools/pqm_duckdb_audit.py --root /path/to/sp500-data
```
Checks duplicate/null keys, membership interval validity and overlaps, invalid adjusted member prices, intervals without any price. Records SHA-256 for inputs before/after analysis, plus sidecar presence.
The result is PARTIAL even if every implemented check passes: daily session coverage, security identity, historical knowledge date, corporate actions and actual halt/exit handling still require independent certification. No source or production changes; no automatic merge.
