# PQM Signal Lab 5.0 ｜ SLX72 → Chat

最新研究分支 `research/pqm-signal-lab-slx72-20261213`，基于 SLX66 的 5f35347c。[综合报告](lab72/REPORT.md) · [事件核验证据](lab72/CHRONOLOGY.md) · [登记](lab72/PLAN.md) · [年度计数](lab72/results/D_years.csv)

**封存现有积极主义转表路线。新合格 Alpha 为零，收益检验零项。** 2010–24 年共有 432 份初始 13D 表型，154 份通过事件日历史身份及下一交易日代理。只有 14 份存在同一报告 CIK 的先 G 后 D 时序，涉及 13 家公司，7 份有共同持有人字段，不能认作 14 次独立积极行动。2018Q4 和 2024Q4 分别只有 Dell、Frontier 的转换线索，均未通过当期指数成员资格。保留明确行动观察库，不再调参。历史不是独立样本外。

## 实际交付和复核

- [SLX67 来源](https://github.com/chan1001/sp500-data/actions/runs/49078052212) 已在 54a7430 保存 lab72/source 下的 V405 大股东及代理表和 V407 年报季报四份脱敏投影、来源许可及校验值。原始大包不入 Git，未重下内部人士库。大股东全库 2025 年仅 11 行，勿当成完整年度。
- [SLX68 身份](https://github.com/chan1001/sp500-data/actions/runs/49078216406) 在 8a6fefc 恢复 SLX12 固定来源的 34,965 条观察。2010Q2–2012Q2 九个季末有身份断档。不要向前借用后来观察。
- lab72/results/chains.csv.gz、original_D.csv、quarters.csv、campaigns.csv、crosswalk.csv 和 precision.csv 为时序、身份、公开行动核对与理想功效。2018 年全球名单 63 行匹配 4 家，2024 年美国名单 35 行匹配 8 行 7 家，名单只用于事后审计。
- lab72/results/report_pairs.csv.gz、denominators.csv、filing_control.csv.gz、date_exceptions.csv.gz 和 cadence_stress.csv 为替代方向。年报 5,636 对、季报 16,979 对。2024 年末 503 只中有 469 只取得至少一种配对，仍缺首发、延期和更正口径。
- [独立回放](https://github.com/chan1001/sp500-data/actions/runs/49078641899) 代码 a6f006d，结果 a38def1。全部 16 份结果与本地逐字节相同，原 21 个合成测试及三个历史截点的前缀核验通过。SLX28 冻结协议未变。未修改正式策略、虚拟盘、北极星和任何定时任务。

复用现有结果即可。离线复算从仓库根目录执行，使用 Python 3.12 与 Node.js，避免重跑 get.py、links.py。

```bash
python -m pip install duckdb==1.4.3 pandas==2.2.3 numpy==2.3.5
sha256sum -c lab72/inputs.sha
sha256sum -c lab72/results.sha
bash lab72/check.sh "$(mktemp -d)"
```

## SLX73 建议

优先从报告时点冲突的原件审计入手。先选 CRM、XOM 极端日期异常和同行正常对照，对照原始 10-K/Q、8-K 业绩公告、NT 与修订链。区分文件日期、首次公开时间、后续元数据更改、预定公告与法定延期。无法恢复时点则停，不能把迟报当经营恶化。通过后另行预登记收益和动量边际检验。保留 SLX62 内部人士资格待核，不扩展信贷或黄金参数。

【WORK阶段完成，可以转回CHAT】
