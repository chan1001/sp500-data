# SLX91 | Fixed multiasset satellite replay
Executed JS daily-NAV capital replay from two exact archived gzip inputs, verified CRC32/ISIZE, finite positive unique columns, common ordered dates and 15 annual resets. 3774 trading sessions, 2009-12-31 to 2024-12-31. 2 core modes x 3 cost/recovery scenarios x 7 fixed configurations = 42, 30 satellite comparisons. Weights fixed at prior SLX85 20% satellite; 10/10 split is structural control, no weight sweep. Core is SLX83 harmonized mirror target RSI70 candidate, not official private fixture. Underlying net sleeve costs retained, annual post-return gross transfer cost 10/30bp. Static satellites from SLX55: cash=60 SPY/30 IEF/10 bills, bond=60 SPY/40 IEF, gold=60 SPY/30 IEF/10 GLD, half=60 SPY/30 IEF/5 GLD/5 bills; each quarterly reset, outer capital yearly. Unresolved-zero applies to core, ETF sleeves unaffected.
## Dynamic vote, primary
| Arm | CAGR% | MDD% | Vol% | Sharpe0 |
|---|---:|---:|---:|---:|
| core |23.750|-23.444|23.150|1.0365|
| SPY20 |22.033|-19.615|20.407|1.0782|
| cashmix20 |21.201|-19.612|19.723|1.0739|
| bondmix20 |21.246|-19.674|19.708|1.0764|
| goldmix20 |21.311|-19.768|19.757|1.0769|
| halfmix20 |21.256|-19.690|19.739|1.0754|
| SPY10_goldmix10 |21.673|-19.640|20.070|1.0781|
0/30 simultaneously beat core or matched SPY20 in CAGR and MDD. Only 1/30 exceeds matched SPY20 Sharpe and Calmar together. 0/30 positive mean log edge against SPY20 after removing best two years. Goldmix20 vs SPY20 all six scenarios loses ~0.72–0.73pp CAGR, wins 5/15 years, negative early and late. Under dynamic vote zero recovery, goldmix20 CAGR20.237/MDD-21.839 vs SPY20 20.963/-23.189 and pure core22.376/-27.705. It improves stress drawdown at cost of return; not new independent alpha. Note goldmix20 has 2% portfolio GLD target from satellite plus any dynamic core gold, not a 20% GLD allocation; do not conflate with SLX83 whole-portfolio gold. No new stock replay or genuine OOS. Python replay.py not independently executed here; JS output persisted and read back. No promotion or SLX28/live/paper/Polaris/tasks modifications.
## Next
Return to genuinely distinct information or architecture; prioritize archived executable price sleeves that can be transported within access limits, or source feasibility for PIT enterprise behavior. Stop repeated static credit/gold timing searches. No further optimization of these weights. SLX89 queue 176 labels / 73 structural versions / 97 IDs. SLX90 stagger findings remain exploratory.
