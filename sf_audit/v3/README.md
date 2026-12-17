# US large-cap history, third audit

Research-only evidence frozen on 2026-12-17 US Eastern time. The comparison panel ends at the 2026-12-15 close. This directory supplements the preceding audit at 0914f7f2e5c289a7eea2e0060ce238ebf474b05b. No price database, private model, brokerage information or executable trading instructions are included.

Run `python3 check_evidence.py` here to verify the exception keys, positive amounts, evidence links and SHA-256 manifest. This offline check is independent of the optional retrieval tools.

## Interpretation

- The preceding 98 security boundaries are supplemented by 354 records in additional_boundaries.csv. They include symbol changes, exchange suspensions, separations and uncertain recoveries. The first blocked session applies to the old issue or old listing. Explicitly inspect issuer, currency, share basis, elections, record dates, later distributions and the linked disclosures before using a record. A name in this file may be a data archive key rather than the historical trading symbol. No credit or recovery is automatic. A null is unknown or inapplicable. A zero in one leg cannot determine the total recovery.
- regular_way.csv records 44 first regular trading dates for newly distributed instruments. Earlier observations of those instruments are quarantined pending verification. This is a targeted list.
- cash_corrections.csv records 14 erroneous dividend legs affecting seven data keys. Each was tested against the actual supplier return convention. To remove a fully spurious dividend D from a return built as (close+D)/prior_close, multiply the adjusted series from the ex date forward by close/(close+D). Never apply this twice or to an unrelated vendor. Distinguish the two historical Allergan keys.
- The issuer announcements and archives linked in each table substantiate the underlying observations. They do not certify investment performance. Later evidence is retrospective. Dates of final proration, bankruptcy distributions, receipt or full liquidity must not be imputed retroactively.

## Optional source tools

Use Python 3.12, DuckDB 1.3.2, NumPy 2.3.5 and pandas 2.2.3. Recovery tools take user-supplied source files, as described in their docstrings. They never replace raw vendor volume. Use fresh output folders. Local source files and package-level derived tables are separate from this repository.

- cmu.py verifies the Carnegie Mellon archive. activity.py uses this output and the archived InfoChimps NYSE dataset. wyeth.py reads the issuer-hosted Bloomberg table using Poppler. finsaber.py and finsaber_alias.py test prices, daily counts and dated symbol aliases. minute_evidence.py checks intraday bars. verify_prints.py validates selected Nasdaq-hosted short-sale evidence against decompressed file hashes.
- rebuild_consideration.py and rebuild_ftd.py reproduce partial transaction and prior-close comparisons. They can download large files. tape.py takes selected FINRA monthly ZIPs and the v2 stock-legs extract. A late trade and a prior-close reference have different meanings. The separate earlier issuer may have continued OTC or received contingent rights.
- sector_sources.csv and sector_aliases.csv are public filing references and identity aids. Use the corrected report period and the filing date separately. The archival report date can be wrong. Do not treat the aliases as a timeless industry classification.
- Qualifying data remain subject to the terms of the original providers. This is an audit record with source links. It is not an offer to redistribute upstream price feeds.
