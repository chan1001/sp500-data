# SLX188–190 | Challenger audit

Run python3 lab190/audit.py from the root. Ran the script with both gzip archives, SLX19 coverage and SLX187 results. Matched 2022–25 growth and drawdown for all four relevant paths to 1e-8 pp in all scenarios. Stats in percent, CAGR at 252, MDD, peak, trough. All dates through 2025 are seen. No production edits.

## 188 Timing and recovery

Read lab83/benchmark.py, tools/pqm_signal_lab_slx07.py daily_flags, slx16 allocate_verified and slx03c2 cash_series. GLD close above its 200 session mean, 126 and 252 session appreciation vote as of month end. At least two selects 50% of reserve, else zero. Vote applied next session AFTER existing holdings accrue returns, reset monthly or at stock events. RSI uses prior row for admissions. No same-close signal capture in that code. Cash is a lagged TB3MS proxy net 20 bp. This is a requested-weight mirror with next-close mark fills, not an independent GLD price or stock execution reconstruction. Three rejected stock orders, one missing holding, 113 gold orders per primary A metrics. No conclusion on exact attainable close fills, original stock universe or actual cash yield.

Correction to SLX187 narrative. unresolved_zero means ZERO RECOVERY of a missing held security, not a flat return. Both series diverge 2012-05-25. SLX15d exit audit and SL03b2 target archive match EP-201205, last $28.75, 1/6 requested. SLX83 records one missing event. El Paso Form 8937 mixed/default consideration $14.65 + 0.4187 KMI + 0.64 warrant. Issuer high/low midpoint values $13.45 and $1.22 for securities, total $29.32. Not a liquidation price. [Issuer filing](https://s24.q4cdn.com/126708163/files/doc_downloads/historical_tax_info/El-Paso-Corp_Form_8937_May_25_2012_Organization_Action.pdf). EP sensitivity combines zero and last-mark wealth paths linearly at assumed value / 28.75, extrapolating above 1. Fees and reinvestment may be nonlinear. Even cash-only proxy restores F/A MDD −25.76/−23.44. Do not treat loss of all consideration as likely or this estimate as historical fills.

## 189 Concentration

Windows ordered F, A. 2011–25 CAGR 24.40/25.56. 2011–23 19.29/19.99. Five-year A minus F CAGR in pp −0.36, +2.31, +1.64. A/F annual log pp median +0.051. Top three years 2025, 2020, 2019 contributed 110% of net log edge. Removing them is post hoc. Results compare exposure plus timing to cash, not proof of timing skill versus constant gold.

## 190 B audit and disposition

SLX18 normalize F = cash_ttm_margin_change. SLX19 selector uses top 20 by change vs matched price momentum, prior identity gate and 60% coverage. Formation 2020–24 active. Before 2021 returns both fall back to SPY. B resets after first January session. Results 2021/2022 sections ordered A, B, matched momentum, SPY (latter three 80% A plus 20% sleeve). The added 2021 year includes missing-event sensitivity from Jan 19. CXO was selected and its acquisition closed Jan 15 [issuer](https://www.conocophillips.com/news-media/story/conocophillips-completes-acquisition-of-concho-resources/). Plausible link only, not a verified trade. B CAGR/MDD 33.18/−17.97 standard vs 33.00/−18.15 adverse, A 34.89/−23.44. Excluding 2021 narrows MDD improvement to 1.67 pp. B is a diversification observation only.

Close factor search. Retain F frozen, A as sole principal challenger. Keep B archived. Future test of A should record votes, next fill, fees and actual cash accrual prospectively alongside F and a fixed reserve allocation control, without retuning or using old samples as new observations.