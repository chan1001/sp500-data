# 15% 回撤与恢复
沿用 SHELTER.md 口径及输入，核对 bridge26_inputs.sha256 后运行 python rescue.py full。base 现行策略模拟，none 为 NVRED。stop 在本轮净值回撤触线后转现金，月末篮子不低于MA100才允许恢复。fast 每日检查恢复。steps 在10%时将股票目标减半，15%清仓，stepsfast 每日检查恢复。两档防守期均不持黄金。breadth 额外要求前六至少四只低于MA50。防守解除仍服从原市场和个股规则。次日收盘执行。
 
rescue.csv 前20年统计至2025，worst5 为各自最差五年平均，resets 为全重置事件数，stops 仅完全暂停次数，multiple 为期末倍数，最后两列为已观察2026至12/15。年度明细按单边10bp，列名末尾为阈值（base/none未使用）。 
15%改善2026，但历史仅2010全年胜出，9年落后，10年持平。两侧阈值历史均不及15%。保留对照，暂不替代NVRED。