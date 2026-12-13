# SLX50–55 来源和失败登记

- 美联储 [SLOOS 索引](https://www.federalreserve.gov/data/sloos.htm)。raw/manifest.json 按季度指向本轮或 lab47 的原始网页，sha256 按解压后字节。2005 四份 txt 不符合首轮 HTML 校验，未重试。reasons/legacy.json 补齐此前遗漏的链接，reasons/manifest.json 单列国内银行表格，covers.json 存整份 PDF 的哈希、链接和首屏文本，无完整 PDF 副本。无唯一链接、网络报错、格式不符分别保留。抓取时间只代表取得存档的时间。
- [2018 年 4 月原件](https://www.federalreserve.gov/data/documents/sloos-201804-fullreport.pdf) 封面公告，PDF 第 10 与 15 页国内银行 1A、4A 人工转录，由 parse.py 核对分母及数值。2019 更新的网页不能决定 2018 年的仓位。[企业融资原因样例](https://www.federalreserve.gov/data/sloos/sloos-202404-table-1.htm)。
- [EBP 版本说明](https://www.federalreserve.gov/econres/notes/feds-notes/updating-the-recession-risk-and-the-excess-bond-premium-20161006.html)。三份 FSR 可访问表网址和哈希见 raw/manifest.json 的 ebp。日期标签统一到月份，不能当成公布日。ALFRED BAA10Y 等沿用 lab43/DECISION.md 与 lab44/credit_pilot 的断点，四次超时后未重试，无连续历史版本。
- [CFTC 官方特殊公告](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm) 人工整理 cot_exceptions.csv。issuance_notice 为声明当日补发对应原定发布日的报告，未推算持仓日。revised_schedule 为 2025 年 12 月 9 日版调整表，部分日期早于通知，不回填为当时已知。缺首发快照与逐期实际发布时间。lab43 的 53 个持仓日不能替代发布日期，分母变动也会改变净持仓比率。
- [SEC 原始数据](https://www.sec.gov/data-research/sec-markets-data/insider-transactions-data-sets) 沿用 lab35 访问限制，未重试受阻文件。[公开候选数据](https://huggingface.co/datasets/XOOMAR/sec-form-4-insider-transactions) 无法凭公开说明核实完整申报人 CIK、多方共同申报、脚注及逐期版本链。未取代原件，未做收益检验。只有获准的源文件可用于逐条验证受理时间、修正、P 码、直接和间接所有权及证券身份。

四份封面补证见 supplement.csv，按原报告直接链接读取 PDF 首页后人工录入。2022Q2/Q3 的 full-report 文件名未匹配脚本，2024Q3、2025Q3 初读未通过文件校验。四份仅保留 URL 和公告时间，未取得整份文件哈希。2018Q2 以 PDF 的票数为准，另附的 data_update 字段记录校对网页的后续修改。网页版本序列均按报告所属调查期编目，需结合更新时间，不能将所有版本默认视为原始首发。
