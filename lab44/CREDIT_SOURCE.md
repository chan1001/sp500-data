# Credit vintage source feasibility (SLX44)
ALFRED official archived download forms explicitly support selecting past vintage dates:
https://alfred.stlouisfed.org/series/downloaddata?seid=BAA10Y
https://alfred.stlouisfed.org/series/downloaddata?seid=T10Y3M
https://alfred.stlouisfed.org/help/downloaddata
Series metadata history starts 2014-01-27, BAA10Y has a 2016/17 discontinuation period, T10Y3M changed Treasury input 2019-06-21. This is not proof that every vintage exists or has complete data. Separate from failed FRED current-vintage request, not a retry. Pilot two fixed decision dates 2015-12-30 and 2020-03-30, observation window previous 120 days through day before vintage. Require exact vintage headers, complete dates within requested range, no values after decision, staleness and missing counts; no returns or threshold tuning. Do not request if access denied, no repeated attempts.
Alternative EBP: Federal Reserve explicitly notes full history can revise every month (2016-10-06 note https://www.federalreserve.gov/econres/notes/feds-notes/updating-the-recession-risk-and-the-excess-bond-premium-20161006.html). Archived report chart values in pp, not original 2020 values, illustrative same observation month in distinct report editions:
month,May2021_Fig1-7,May2023_Fig1.12,2025_Fig1.9
2020-03,1.12,1.210043697,1.23333435533859
2020-06,-0.01,0.043487313,0.0459941949305387
2020-12,-0.54,-0.511471925,-0.5265529834126
Sources:
https://www.federalreserve.gov/publications/May-2021-accessible-version.htm
https://www.federalreserve.gov/publications/2023-may-financial-stability-report-accessibility-tables.htm
https://www.federalreserve.gov/publications/2025-financial-stability-report-accessibility-tables.htm
2021 report uses mid-month date labels and 2 decimals, later month labels and more precision. Compare monthly chart observations only; note possible definition differences. June changes sign. Do not treat these as values available in June2020. Sparse report snapshots are promising for conservative release-date research only, not full monthly vintages; verify each report issue date, revisions/corrections, exact series and latest available observation before admission. No new alpha candidate.
