# 固定六方案执行审计
复用本分支 alpha_audit 的 README、cycles、policy、regime 数据和 fingerprint.py 的 audit.db。取得 chan1001/pqm-paper-2026 的 release/pqm-a1gld-2027 下 live2027 模块（见 engine.sha256，下载脚本在内容末追加一个换行），依次 python core.py、gated.py、fills.py、tails.py。生成的中间目标仅用于研究。未向实盘分支写入任何内容。

## 目标对账
core.py 从历史年末成员和相邻年末调整价重排Top6，B3按存档篮子手工重构，未独立认证当年GICS。使用正式 market_step、basket_month_end、archived_rsi14_last、evaluate。历史日历来自SPY，未绕过正式年度/日历门槛去运行2027专用step。2017年非活跃Top6部分月份缺历史，未用于当时实际选中的模式。2017–25，不拦截RSI时与存档2262天全符；启用live_candidate后12天不同，见core.log。原先把冻结意向称为已含RSI70的目标不准确。
2006–25从原意向逐日重新走入场，用最多500根收盘计算RSI，后九年与core匹配。此前11年未独立重建选股。gated.csv archive原意向；gate加入RSI，缺失报价时按现金利率占位；liquid为事后移除缺失收益区间并重新分配，仅敏感性。UST与旧AGN缺失RSI而推迟，EP已获准，后继报价缺失并不会自动取消已有资格。327条存档意向不构成实际成交证明，未取得当年成交凭证。此前正式 planner 要求可交易原价及数量精度，不能由此推断历史成交。
## 执行敏感性
2019–25 GLDM拆股修正，股票上游调整收益，AlphaPilot原价作订单数量网格，SBNY用上游Tiingo原价。每次买卖差额调用正式floor_qty向下取整，退出全卖，预算不够时按比例缩量。资产价值按总收益漂移，相当于分红再投；不是严格整股逐笔账本。wait=0假设同日可用卖款，wait=1如原现金不够且有卖出，整批买单延后一交易日按原金额重算数量，若新调仓到来则替换旧意向。模拟不等同正式资金证明、结算或真实价格。old原意向，RSI重建，single仅缺SBNY，missing同时缺BBWI，重新算2022入场、波动及均线。并非建议以替代股实际下单。
## 尾部
tails.log 为SPY跌超2%且GLD跌超1%的54个交易日平均和最差结果。tails.csv 按历史每日收盘漂移后仓位施加黄金瞬跌10%、股票不动或同时跌7%的单次冲击，均值与最差值不代表概率。cash将黄金收益替换成国债现金，持仓信号保持；年度行列为全年收益及年内回撤。以上均为已见样本，未作实盘预测。
