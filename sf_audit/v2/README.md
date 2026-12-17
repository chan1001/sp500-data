# SF 历史行情核验第二版

本目录是[第一版](../README.md)的增量。行情检查到 2026 年 12 月 15 日，完整年度回放截至 2025 年 12 月 31 日。所有更正只作用于研究副本。原始行情、正式程序和调度均不改动。可从[增量压缩包](SF_Audit_Extension_v2.zip)取得本目录中的程序和公开取证表。独立复算还需要父目录及仓库原有分片。

## 如何看结果

| 问题 | 检查结果 | 逐项记录 |
|---|---|---|
| 退市后是否仍给旧股报价 | 原 148 个缺价日有 144 个属于 78 次公司退出。已列出基础现金、换股、附带权利与证据。另 4 个涉及停牌或转场外，清偿额未知 | [缺价原表](../results/missing_audit.csv) · [新增条款](entitlements.csv) · [归并后 98 条](evidence/ledger.csv) |
| 主备篮子是否因缺价中断 | 36 条历史路径的 17,280 次检查均能识别退出原因，未出现无法解释的缺价。执行前拒绝 7 个已经失效的旧股目标 | [按路径统计](evidence/basket_audit.csv) · [事件流水](evidence/actions.csv) |
| 行业能否按历史日期重现 | 252 个月末的前六名未变，跨行业三只组合有 58 个月不同，其中 5 个在 12 月 | [行业证据](evidence/groups.csv) · [新旧对照](evidence/basket_changes.csv) |
| 价格是否有成交证据 | 36 条路径共 21,281 个调仓目标和 4,772 个普通清仓。25,553 个有底库正量，187 个有部分成交，313 个仍无量证据 | [路径覆盖](evidence/coverage.csv) · [缺量证券日](evidence/volume_checks.csv) · [部分成交](evidence/partial_activity.csv) |
| 是否能把外部差异直接写入行情 | 4,905 个季末样本有 4,892 个得到原价支持，12 个仅另列估值，1 个仍有分歧。原始信号和成交字段不使用事后公布的报告 | [首次复查](evidence/quarter_review.csv) · [第二管理人](evidence/manager_cross.csv) · [清算参考](evidence/clearing_quarters.csv) |

## 回放中实际改变了什么

2006–2025 年沿用原有信号与成本。下表为 12 月形成组合、收到对价的模拟延迟为两个交易日的情景。年化为整段净值的几何复合收益率，最大回撤按日末净值计算。下列均为研究结果。

| 模型 | 原年化 | 新年化 | 原最大回撤 | 新最大回撤 |
|---|---:|---:|---:|---:|
| base | 22.34% | 22.00% | −24.74% | −23.44% |
| NVRED | 26.65% | 25.81% | −22.49% | −22.49% |
| SF | 24.92% | 24.33% | −23.74% | −22.69% |

- [36 条路径](evidence/replay.csv)按 12 个形成月各跑 3 个模型。SF 年化在 12 个形成月均低于 NVRED。各路径共享大部分历史，不能按 12 组独立样本计算置信度。[逐年收益](evidence/annual.csv)单位为小数。
- 1,607 条候选行业中，1,415 条来自当时已公开的行业 SPDR 持仓，29 条来自 Vanguard 行业基金，158 条来自指数纳入资料，2 条来自 2018 年分类转换。另 3 条为 2005 年 3–5 月 SHLD 的同期 SIC 代理，早于首次配置。回放期所用记录全部有带日期的行业证据。只取排到前六且已见三个行业所需的部分，不能当作全市场逐日 GICS。
- 对基金持仓采用已提交日期，限形成日前 450 天内，年度内重排沿用形成时行业。[基金清单](sec_manifest.csv)中 2011-08-26 和 2015-06-08 两份的报告截止日按正文分别校为 2011-06-30 和 2015-03-31。基金持仓可能滞后于分类变更。社区历史快照不参与最终分组。
- 例如 [2015 年 12 月 4 日披露](https://www.sec.gov/Archives/edgar/data/1064641/000095012315012431/b30389a1nvcsr.htm)支持将当时的 NFLX、AMZN 同归可选消费，ATVI 属信息技术。当年末跨行业组合从 NFLX、AMZN、NVDA 改成 NFLX、ATVI、HRL。只还原当年分类会使 SF 年化提高 1.48 个百分点，只还原 2013 年则降低 1.02 个百分点。[单项检验](evidence/robustness.csv)不能相加。
- 8 个不同事件产生 93 笔重复路径下的应收，逐笔对应后续模拟到账。7 条失效调仓目标被拒，另有 12 条旧目标在非全量调仓时被标记。延迟 1、2、5 个交易日的 SF 年化分别为 24.49%、24.33%、24.31%。[到账敏感性](evidence/settlement_tests.csv)只反映假设，未取得托管回单。
- [延伸至 2026 年 12 月 15 日](evidence/extension.csv)只针对 12 月形成的三条路径，SF 的 504 次月末检查中有 92 次遇到已失效证券的历史缺口，[未解释列](evidence/extension_baskets.csv)全部为 0。延伸检查覆盖前述完整时期，不能叠加计数。

## 价格和公司行动的适用边界

1. 主表按 2000-01-03 起的 6,779 个交易日组织，有 3,401,909 个成分股日。3,401,729 个通过价格层，180 个隔离，其中 148 个缺价。按[标普公告复查](membership_review.csv)，仅替换 2020-03-02 当日提前出现的 IR，恢复 XEC 并保留 TT。原始归档保持原状。证券分段标识只在本版本内使用。
2. 旧股缺价不可前填或设为零。25 条原有记录与 78 条本次事件有 5 条重合。新增条款表中有 34 笔不含股票、19 笔无基础现金、25 笔现金加换股。例如 ANSS 最终按 [Nasdaq 更新](https://www.nasdaqtrader.com/TraderNews.aspx?id=ECA2025-373)采用 199.91 美元和 0.3399 股 SNPS。ledger.rights 只计算当时有权旧股的未取整权益。零股、权证、特殊分红和或有支付单列，确认收讫前可用现金与股份增加量均为零。历史模拟仅对实际碰到且有对价序列的事件回放。缺乏必要对价时中止，不保证任何新增策略可直接结算全部 98 个事件。
3. [Stooq 对照](evidence/stooq_years.csv)匹配 2,299,721 对日变动，3,042 对相差超过 1 个百分点。另复查 3,135 对旧档异常。[前日持仓命中](evidence/held_flags.csv)去重为 40 个证券日，按原价、分红、拆股、分拆或历史新闻核对，参见 [AV](evidence/av_held.csv)、[Stooq](evidence/stooq_held.csv) 和[特例重算](evidence/reconstructions.csv)。同源风险、未覆盖日期与交易时点差异仍然存在。高差异标记不能直接用于剔除历史样本。
4. 有效报价中 3,087,531 行有正量，39 行原零量有外部价格依据。2009-08-03 起的 17,642 行缺量记录在 1,786 份 FINRA 文件中均找到对应的正成交记录。[单一交易报告设施](https://www.finra.org/sites/default/files/2020-12/short-sale-volume-user-guide.pdf)只覆盖部分市场。未把这部分成交股数填入整日总量。另 296,517 条早期记录仍缺量。
5. 对普通股统计全量调仓后的目标和普通清仓，目标包含已持有的股票。统计不代表实际委托数，也不含基金及应收兑现。12 月形成的 SF 路径在 693 个调仓目标与 129 个清仓中，819 个有供应商正量，另外 3 个 EP 均有部分成交且次日清算参考价与底库相同。跨全部路径仍缺量的 313 次检查去重为 62 个证券日。退出指数但仍存续的持仓另查原始行情。
6. [SEC 公布的清算数据](https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data)以次交易日结算记录的前收作复核。2007-04-05 至 2016-09-02，47,647 个无量股日中 26,349 个可比，25,842 个在半美分内，30 个差异超过 1%。用历史代码和标识散列限制匹配。缺档不跨日顺延。清算参考价可能滞后或使用不同拆股单位，未交割数量不能解释为成交量。[大额差异](evidence/clearing_flags.csv)保留原始尺度，包括 JCI 的一拆三。
7. [季末估值](evidence/fund_marks.csv)覆盖 66 个季度。首次反算有 4,718 条支持底价。对剩余 187 条复查 State Street 13F，有 174 条支持底价。最后 13 条再对照 Vanguard 13F。基金与两份管理人报告均支持同一美分的 12 条仅在 valuation_override 中另列。CEPH、BMC、LSI 各有一次额外清算参考价一致。2003-06-30 MOLX 仍保留原值。调整只改变 24 条相邻估值收益，逐组跨两日财富不变。不同机构可能共用价格来源。
8. 2009-07-16 SPY 的归档价 93.11 与其他档案及次日清算参考价 94.12 不同。更换这个点或 ATI 的争议点不改变 36 条路径的调仓指令。另用 6 个 SPY 清算异常日，或全部 6,467 个匹配的另一份 SPY 日线重算趋势判断，保留原复权因子。[两组检验](evidence/benchmark_stress.csv)均未改变指令。不同时间截取的日线不能直接认定为交易所收盘。

## 复算

使用完整仓库和 Python 3.12，不启用优化模式。增量 ZIP 只含本目录的程序及证据，解压到第一版所在仓库根目录。先核对原始文件，再在可写副本内运行。计算脚本会重建部分 evidence 文件。新输出路径应当不存在。

```bash
python -m pip install -r sf_audit/v2/requirements.txt
(cd sf_audit/v2 && sha256sum -c files.sha256)
(cd sf_audit && python -c 'from reproduce import restore; restore()' && python -m unittest test_repair && python verify.py)
python sf_audit/v2/test_v2.py
```

以下命令使用仓库的六个历史分片和冻结证据，无需重新下载行情。每条命令使用独立进程，避免基线模块的全局状态串入下一次运行。

```bash
python -c "import sys; sys.path.insert(0,'sf_audit'); from pathlib import Path; from rebuild_grid import mirror; mirror(Path('db'))"
python sf_audit/v2/ledger.py
python sf_audit/v2/rankings.py db
python sf_audit/v2/classify.py
python sf_audit/v2/sector_replay.py db
python sf_audit/v2/extension.py db
python sf_audit/v2/sensitivity.py db
python sf_audit/v2/impact.py db
```

构建延伸报价表需要 [data 发布页](https://github.com/Johnbrick123/sp500-data/releases/tag/data) 的 prices.parquet 冻结版，以下命令将其命名为 latest.parquet。冻结样本为 237,070,423 字节，SHA-256 为 `0e01cd5b16af4eb5cd3a86b9981440e0c347a1493eeded0f2951b0b288ef84ba`。该发布页会滚动覆盖。后续同名文件不可替代冻结样本。

```bash
python sf_audit/panel.py --db db --quotes latest.parquet --output screen.parquet
python sf_audit/v2/panel_v2.py screen.parquet latest.parquet new.parquet
python sf_audit/v2/coverage.py db latest.parquet new.parquet
```

### 独立复核所需的外部归档

以下步骤可选。文件按清单给出的 URL 与摘要存入本地缓存。公开目录不附全量外部行情。SEC 数据按其访问规范读取，FINRA 核对默认使用现有缓存。以下命令仍从仓库根目录运行。

| 用途 | 本地缓存和对应脚本 |
|---|---|
| 行业与季末估值 | sec_manifest.csv 和 early_funds.csv 的 URL 末段存入 sec，vfi_manifest.csv 存入 vfi，spy_manifest.csv 存入 spyq。vanguard.csv 中的 URL 倒数第二段加 .htm 存入 vanguard。两份 manager 清单按 filename 存入 filings。依次运行 extract_sector.py sec、secondary.py vanguard、classify.py、fund_marks.py sec vfi spyq screen.parquet、final_marks.py filings、manager_cross.py filings，脚本均在 sf_audit/v2 下。 |
| 清算前收 | 将 clearing_manifest.csv 中 182 份 ZIP 按 URL 末段存入 ftd。运行 `python sf_audit/v2/clearing.py ftd screen.parquet latest.parquet separate_results`。核验摘要和 ZIP 完整性，有尾部计数时逐表核对。按当期代码及 clearing_ids.csv 中的标识核对，明细输出至 separate_results。 |
| 部分成交 | `python sf_audit/v2/finra_activity.py screen.parquet finra separate_results`，可加 --download。对照 evidence/trf_manifest.csv 的日期和摘要。2010-11-22 的 FNSQ 文件未通过验证，使用同日 FNYX。再运行 `python sf_audit/v2/partial_activity.py finra`。 |
| 日线差异 | 使用 [ARKMD](https://github.com/ARKMD/stooq/tree/6ae7c9b04dc8b98612d1ee9594baa64362b4ade1) 与 [Pooksoft](https://github.com/Pooksoft/PooksoftSP500EquityPriceDataSet/tree/19a3f02fd0751beebae28e790ed55f0c443ad59a) 固定提交的源码 ZIP。依次运行 `python sf_audit/v2/compare_extra.py screen.parquet stooq.zip av.zip sf_audit/v2/evidence`、`python sf_audit/v2/assess.py latest.parquet av.zip`。 |
| 特例与敏感性 | 见 [证据索引](references.csv)。运行 `python sf_audit/v2/special_cases.py candles_1m.csv.gz opt09.parquet` 和 `python sf_audit/v2/benchmark_check.py db latest.parquet candles_daily.csv.gz`。此处 opt09.parquet 为索引中 SPY_OPTIONS 的 2009 年文件。 |

研究只对本次历史样本、已核实身份及回放路径负责。遇到未知收购对价、不可验证的活跃标的缺价或新的身份断点，保留异常记录并停止依赖该价格的计算。
