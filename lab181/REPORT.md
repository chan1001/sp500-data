# SLX179–181 | Monthly diagnostic

Run node lab181/test.mjs. Fixed month-start LOCK requests from evidence/sl03b2_frozen_target_bridge.json. 24 months in 2024–25, 22 invested. Eight tickers covered. Month-end to month-end returns assume execution at signal close, omit intramonth trades, fees and reserve yield. No daily individual execution series recovered. Neither F nor A replicated.

Monthly percentage inputs from https://portfolioslab.com/symbol/{ticker} for NVDA, RCL, VST, AXON, TPL and UAL. META checked against https://www.digrin.com/stocks/detail/META/price and PLTR from https://www.digrin.com/stocks/detail/PLTR/price adjusted monthly closes. All rolling windows exclude the return month. Same stock list and total starting equity each month, tolerance 1e-10.

Each triple gives return, month-end drawdown and annualized sample volatility in percent for 2024, 2025 and combined. Last two counts are monthly wins and losses vs original.

- ["original",[105.705,-5.113,23.97],[25.137,-8.366,20.712],[157.414,-8.366,23.226],0,0]
- ["equal",[105.705,-5.113,23.97],[21.626,-8.658,18.055],[150.192,-8.658,22.317],3,7]
- ["inverseVol",[103.875,-6.304,25.524],[21.421,-8.663,18.033],[147.547,-8.663,23.095],10,12]
- ["inverseDown",[109.277,-6.666,27.33],[23.651,-14.524,28.036],[158.772,-14.524,28.242],12,10]
- ["ERC",[104.078,-6.293,25.413],[21.379,-8.346,18.196],[147.707,-8.346,23.102],12,10]

Equal matched 2024 by construction. Downside inverse RMS reached 92.66% PLTR in August 2025 and lost 14.52% in November. The only cumulative improvement came with greater concentration and drawdown. No promotion or parameter search. Require longer daily matched execution before generalizing.