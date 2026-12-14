# AlphaPilot 2016–2025 价格审计 · 2026-12-14
独立研究。冻结目标来自 SLX166 分支 evidence/sl03b2_frozen_target_bridge.json 的 base64 字段解码并 gzip 解压为 targets。上游 Johnbrick123/sp500-data 的 GitHub Release data 下 prices.parquet、membership_intervals.parquet 分别存为 ref.parquet、m.parquet。未证实与策略原始行情快照相同。AlphaPilot data_urls 下载 kline/1d/us/2016.parquet 至 2025 及 splits/us、dividends/us、ciks/us、profile/us 表，路径斜线替换成下划线。校验 sha256.txt 后用 Python、DuckDB、NumPy 执行 python replay.py。未转载原始数据。
按成分区间和同一前收日比较。仅映射 CVC-201606 到 CVC。AlphaPilot 收益估算为（收盘价+当日每股分红）×拆股倍率/前收盘价−1。未单独估值分拆证券、并购对价或同日复合行动。coverage.csv 为逐标签可比数。exceptions.csv 中 rr 是上游收益，ar 是重建收益，b 是绝对差异基点。差异不判定责任来源。
707 个历史标签中 660 个至少匹配一天。1267109 个参考收益中匹配 1233048。超过 100bp 的差异由原价 2662 条降至仅拆股 2556 条，再降至计分红 474 条。涉及168个标签。
固定目标按执行日收盘至次日收盘，末日4条无后续区间。8208条中8177条可比，9条差异超过10bp。SBNY缺31条。现金收益及成本均为零，每日按目标权重，未重新选股。年化用十年，Sharpe 用252日年化、无风险利率0。
上游 CAGR 28.207375%，最大回撤 -27.336527%，Sharpe 1.148332。替换可比收益且保留 SBNY 上游收益为 28.207472%、-27.337347%、1.148339。缺口填零为28.466313%，仅为偏差实验。不能推断完整策略、幸存者偏差或选股排序不受影响。
