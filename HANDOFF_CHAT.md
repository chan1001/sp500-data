# PQM Signal Lab 5.0 ｜ SLX55 → Chat

最新研究分支 `research/pqm-signal-lab-slx55-20261212`，从 SLX48 的 fbea711c 开始。[综合研究报告](lab55/REPORT.md) · [登记](lab55/PLAN.md) · [证据与失败记录](lab55/SOURCES.md) · [主检验结果](lab55/results/pairs.csv)

**四项主检验零通过。** 2010–24 已见历史，60 次季度决策，仅 7 段净收紧。60% SPY、30% IEF，10% 储备按银行净收紧正值持黄金，否则现金。相对事后同平均黄金目标年均对数收益差 +0.151 个百分点，Holm p=0.656，去掉 2013、2024 后 −0.002。落后固定黄金 0.143、落后季末 vote2 约 0.088 个百分点。收紧同时需求弱也无增量。旧 Q4 规则维持探索性，停止择时调参。R35 只有历史代理，现金流率仅四个有效年，无新候选可取代 PQM。

## 数据与重跑

- lab55/raw 和 lab47 原件按 raw/manifest.json 定位。lab55/covers.json、supplement.csv、reasons 记录公告与历史表。results/quarters.csv 区分公告、更新与交易上界，results/vintages.csv.gz 保存 112 版图表。1990–96 缺当期报告，不允许拿回溯值交易。116 季配对，89 季明确 PDF 公告日，主样本 60/60 有公告，仍不保证文件自首发未变。
- results/checks.csv、revisions.csv、financing.csv、ebp_revisions.csv、cot_exceptions.csv（最后一个在 lab55 根目录）供复核数据限制。results/decisions.csv、nav.csv.gz、metrics.csv、annual_log.csv、quarter_log.csv、attribution.csv、runs.csv、interactions.csv 保存全部策略、对照与压力路径。
- 在仓库根目录使用 Python 3.12 和下列命令，工作目录选新的临时目录。只使用封存输入。archive.py、covers.py 为一次性来源取证，不要重复抓取。

```bash
python -m pip install duckdb==1.4.3 pandas==2.2.3 numpy==2.3.5 beautifulsoup4==4.15.0 lxml==6.1.1
sha256sum -c lab55/results.sha
bash lab55/check.sh "$(mktemp -d)"
```

登记 fafdc482、来源 8316a792 和 72b355a3、回放代码 2a2185b1。依次核验 SLX28 冻结、SLX32 和 SLX42 旧结果、SLX55 输入、SLX47 的 15 个 Q4 与 SLX48 年度差。三次研究操作均为独立分支指定文件触发，无定时器。

## SLX56 建议

优先取得获准的 SEC Form345 原件，先执行 lab35 原登记的数据试点。没有受理时间、共同申报人去重、脚注和证券映射，不进入收益测试。备选为可追溯逐月首发的 EBP 或逐周实际发布的 CFTC 文件。三个 EBP 快照有 8 个月跨版变号，CFTC 调整安排不足以证明首发。库存、并购和资本开支仅保留解释用途，71 季中 36 季至少一个答题组不足十家。未获新来源则暂停，不复活淘汰因子。SLX28 冻结协议、正式策略、虚拟盘、北极星及全部定时任务保持原样。

[GitHub 独立重跑](https://github.com/chan1001/sp500-data/actions/runs/49065745731) 成功，封存提交 593e6acb。18 份结果均通过 results.sha。与本地对照，17 份逐字节相同，含 3,775 行、20 条净值路径。attribution.csv 只有一个接近零的季度差额相差 1.39×10⁻¹⁷，不影响决策。

【WORK阶段完成，可以转回CHAT】
