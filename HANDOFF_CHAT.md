# PQM Signal Lab 5.0 ｜ SLX62 → Chat

最新分支 `research/pqm-signal-lab-slx62-20261213`，基于 SLX56 的 26e0ce70。[综合报告](lab62/REPORT.md) · [准入决定](lab62/DECISION.md) · [来源和许可](lab62/SOURCES.md) · [试点统计](lab62/results/audit.json)

**完成五表数据试点，暂停收益检验。** 2018Q4、2024Q4 合计 79,555 份不同申报，按年末历史身份代理初筛 152、275 条直接普通股购买明细。SPG 11 名报告人共享限制股股息再投资脚注。LUV 同一报告人的 193 条明细占2024Q4 样本初筛总额 86.51%。有一份申报日期写作 2018 年，受理在 2019 年。任何一项都可能扭曲信号。没有合格新 Alpha，未判断内部人士信息是否有收益价值，未修改 SLX28、实盘、虚拟盘、北极星或定时任务。

## 复用与核验

- [SLX57](https://github.com/chan1001/sp500-data/actions/runs/49074068717) 固定 Harvard Dataverse V430.0，lab56/results/metadata.json 及 lab62/source/manifest.json 保存五表 3,412,122,723 字节的文件号、大小、MD5、SHA-256 与字段。原始大包未入 Git，临时缓存可能过期。
- [SLX58](https://github.com/chan1001/sp500-data/actions/runs/49074282383) 已封存 lab62/slices 下两季五表脱敏数据、计数、错误日志摘要与 CRC 状态。无须重新抓取。lab62/results 下有文件级时间、候选、身份、异常、交易价格与集中度。lab62/originals.csv 记录两份发行人表格的人工复核输入，不包含整份原件。
- [SLX61](https://github.com/chan1001/sp500-data/actions/runs/49074607999) 的 lab62/source/adjacent.json 记录 13F、大股东申报、代理文件及年度报告抽查。只保留字段、覆盖率和哈希，不是完整持仓库。
- [SLX62 独立回放](https://github.com/chan1001/sp500-data/actions/runs/49074896605) 成功，68557ccc 封存 13 份结果，逐字节匹配本地。另有本地补做的 lab62/amend.py 和 amend.csv，按原日期、发行人和报告人集合检查修订关联，单独校验。

仓库根目录使用 Python 3.12，以下命令只读取封存的研究数据。为避免重算，日常直接读取结果即可。

```bash
python -m pip install duckdb==1.4.3 pandas==2.2.3 numpy==2.3.5
sha256sum -c lab62/results.sha
bash lab62/check.sh "$(mktemp -d)"
python lab62/amend.py
sha256sum -c lab62/amend.sha
```

## SLX63 优先安排

先决定能否获得独立完整的申报索引、公开时间证据和跨季修订链。若具备，沿用两个试点季度，按公开日补齐历史证券身份、股类与同口径报价，逐笔排除员工计划、关联持有人和非自主交易。惯例识别还需要至少三年完整既往交易。未通过前禁止把缺失编码为零，也不运行任何收益测试。

若缺乏新证据，优先研究同一持有人从 13G 到 13D 的公开变化能否可靠识别。先处理共同报告人、意图文字、修订及发布时间。无需恢复年度信贷减仓或调整黄金参数。研究交回 Chat。

【WORK阶段完成，可以转回CHAT】
