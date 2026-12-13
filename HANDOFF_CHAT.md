# Signal Lab 5.0 | SLX42 → Chat
【WORK阶段完成，可以转回CHAT】

仓库 chan1001/sp500-data，分支 research/pqm-signal-lab-slx42-20261212。SLX35 基线 1f55f250，检验登记 4b35f741，数据 c0f70bda，复算程序 108fa0bf，结果 26653099。请先读 [综合研究报告](lab42/REPORT.md)、[登记](lab42/PLAN.md)、[事后归因说明](lab42/ADDENDUM.md)。前序 lab33–35/DECISION.md 保留。全部属于已见历史。禁止修改实盘策略、虚拟盘、北极星、定时任务及 lab28/lock.json。

**结论** 8 项主检验全部未通过，无新增真实未来验证候选。量能确认、低 MAX 融合、条件延迟、量能风控及本版各半架构停止。提前回补只改变 2022 年 2 月一个形成日，不能确认。双周期残差混合后八年落后，现金流旧对照去最佳两年转负，盈利、资产增长、质量与缺少身份凭证的 FCF 不复活。黄金与现金需在相同股票权重下比较。10% 底仓可能提供储备收益，动态黄金与 IEF 接近，不能认定存在独立择时能力。没有复刻正式 RSI70。

## 数据与复算

- [源数据作业](https://github.com/chan1001/sp500-data/actions/runs/49059700427) 只取得 CFTC 2024 TFF。lab42/external/status.json 记录利差超时，lab35/results/summary.json 记录 SEC 403，禁止绕过或重复请求。不要再执行 source.py。
- [离线复算作业](https://github.com/chan1001/sp500-data/actions/runs/49060130251) 成功。独立环境读回 24 个结果文件与本地逐字节一致。4,025 个日期、213 条净值序列的矩阵最大绝对差 0。这是同代码复现。研究依赖用 inputs.sha、results.sha 及原 SLX 哈希清单核对。
- lab42/results/ 中 metrics.csv 为分段指标，pairs.csv 含单侧检验和压力结果，annual_log.csv、attribution.csv、rolling5.csv、edge_corr.csv、daily_corr.csv 为归因及相关，nav.csv.gz 是每日净值。picks.json、coverage.csv、identity_gaps.csv、link_summary.csv、gate.csv、states.csv、exposure.csv、accounting.csv 为样本及执行记录。ic.csv、overlap.csv、decay.csv、factor_corr.csv 为横截面检验，long_panel.csv、eras.csv 为长期同步比较。cot_not_tradable.csv 仅持仓快照。formula_review.csv 在 lab42 根目录。
- Python 3.12、duckdb 1.4.3、pandas 2.2.3、numpy 2.3.5。默认直接读取封存结果。必要时在干净临时副本运行下列命令，已有 SLX18 prepare 工作目录可代替 mktemp。浮点或压缩器版本差异需另行做数值核对。

```bash
git switch research/pqm-signal-lab-slx42-20261212
sha256sum -c lab42/inputs.sha
sha256sum -c lab42/results.sha
bash lab42/check.sh "$(mktemp -d)"
sha256sum -c lab42/results.sha
```

## 下一步 SLX43

1. 优先复核 identity_gaps.csv 中低 MAX 与动量的差异、实际持仓缺价及现金结算，并评估历史缺量导致的样本选择。这是审计工作，不能事后删掉失败证券。
2. 若能合规取得 Form345 两季原包，按 lab35/plan.md 做披露时点和多持有人审计。否则优先补 CFTC 实际发布时间与修订版本。没有新数据则暂停，不再扫描同一时期的量价参数。
3. 若另立配置问题，预先定义固定股票风险预算下现金、国债与黄金的对照，区分储备收益和尾部保护。当前证据不足以启动新未来家族。SLX28 原计划保持冻结，是否具备实时封存凭证须单独核实，不在本分支部署。
