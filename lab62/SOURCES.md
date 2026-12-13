# 来源与证据链

**Attila Balogh**, [Layline insider trading dataset](https://doi.org/10.7910/DVN/VH6GVH), Harvard Dataverse V430.0, 2026-05-21 UTC. Balogh, A. [Insider trading](https://doi.org/10.1038/s41597-023-02147-6). Scientific Data 10, 237 (2023). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). 原作者未背书本研究。SLX56 metadata.json 固定发布版本，SLX57 manifest.json 含公开下载地址、原始字节 MD5、SHA-256、UTC、成员名与 CRC。仅处理五张核心表，未执行第三方代码，未购买服务，未访问 SEC。

改动包括按 filingDate 截取 2018Q4 和 2024Q4，去除地址、姓名和签名信息，保留公开申报编号与 CIK，URL 和自由文本采用 SHA-256 前 96 位，附少量英文关键词标记。候选表中的私募、计划、关联等标记按整份文件归纳，可能对应其他交易，不能自动证明或排除交易类型。大文件仅在独立运行环境和分支临时缓存中使用。完整文本须由哈希一致的原件按 accession、filer、id 复查。读取主 CSV 到末尾并核对 CRC，记录错误日志哈希和行数，不持久化个人联系方式。

[作者目录](https://www.balogh.net/layline/)另列三套独立发布的数据，来自同一作者，不能作为独立原件确证。均为 CC BY 4.0。SLX61 只做抽选表的来源、结构及汇总统计审计。

- [Institutional holdings](https://doi.org/10.7910/DVN/TZM1QT) V256.0. Balogh, A. [Mapping the ownership of public firms](https://doi.org/10.2139/ssrn.4378976), 2024.
- [Shareholder activism](https://doi.org/10.7910/DVN/SHB2EC) V405.0 和 [Corporate filings](https://doi.org/10.7910/DVN/WACGV5) V407.0. Balogh, A. [Finding the right fit: Value creation in activism through human capital](https://doi.org/10.2139/ssrn.3983251), 2023.

## 方法依据

1. Cohen, Malloy & Pomorski, [Decoding Inside Information](https://doi.org/10.1111/j.1540-6261.2012.01740.x), Journal of Finance (2012)。以此前连续三年同一日历月的交易识别惯例行为。固定两个第四季度无法恢复完整交易历史，缺历史者不可归为非惯例。
2. Bonaimé & Ryngaert, [Insider trading and share repurchases](https://doi.org/10.1016/j.jcorpfin.2013.03.003), Journal of Corporate Finance (2013)。启发本轮对公司实际回购与个人买入是否同向的数据核验。实际季度回购须到披露后使用，年度支付、回购授权与季度实际执行不可互换。
3. [信息传播时间研究](https://business.columbia.edu/sites/default/files-efs/pubfiles/19212/1.info_dissemination_wp.pdf)。受理时间不能自行证明公开传播时点。本文没有将早年传播延迟的经验数值套用到两个试点季度。
