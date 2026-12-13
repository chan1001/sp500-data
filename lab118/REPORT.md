# SLX118 | 黄金储备的收益归因与删年下界

2010–2025，SLX42 已见历史，10bp，年均对数差（百分点）。沿用非对称回补代理，非正式 R35。直接读取 lab42/results/pairs.csv，未重跑交易。两种股票组合共享黄金行情，不能当独立重复试验。

|股票组合|股票目标乘0.9后留现金|10%黄金替代现金|剩余储备动态转金|合计相对原现金策略|合计去最佳两年|
|---|---:|---:|---:|---:|---:|
|动量|-1.124|0.784|0.546|0.206|-0.652|
|SPY|-0.917|0.776|0.526|0.385|-0.488|

动态沿用月末三取二，投全部剩余储备。动态增量最佳两年占累计净增量 96.73% / 100.13%，其余14年年均 +0.0204 / -0.0008。固定替代现金去自身最佳两年仍 +0.401 / +0.389。动量最大回撤原 -27.98%，减仓现金 -25.35%，固定 -24.95%，组合 -25.67%，纯动态 -29.26%。不同净值峰谷，不做回撤加法归因。

对任意相同两年删除，固定及动态各自剩余均值均不低于删除各自最佳两年后的均值。故组合对减仓现金剩余均值至少 +0.421 / +0.388。实际删除该组合相对减仓现金最佳两年为 +0.499 / +0.454，其中固定贡献至少 80.30% / 85.63%。仅针对这组删除的占比下界。逆境年份并非预测。早期动态增量均负，后期均正。与 SLX55、91 的不同资产及期间不拼接。

保留固定黄金作为储备对照，动态为周期性候选。双残差沿用117定位。无新增合格Alpha，保留SLX28、97 IDs/176 labels/73 versions及全部失败，不改正式策略或任务。

## SLX119
优先核对逐年配对，固定删除2024和2025及核对动态最佳两年，若已有结果则复用。缺逐年文件时仅做可识别边界，勿猜年份。无参数搜索。

## Reproduce from repo root with Node
```js
function audit(csv){
const rows=csv.trim().split(/\r?\n/).slice(1).map(l=>l.split(','));
const out={};
for(const [name,f,d,b,x,y] of [['mom',59,43,60,40,41],['SPY',56,53,57,50,51]]){
const v=(i,j)=>{if(+rows[i][0]!==i||!isFinite(+rows[i][j]))throw Error('input');return +rows[i][j]*100};
for(const j of [3,5,6,14,15])if(Math.abs(v(f,j)+v(d,j)-v(b,j))>1e-6||Math.abs(v(x,j)+v(d,j)-v(y,j))>1e-6)throw Error('bridge');
out[name]={cashDrag:v(x,3)-v(f,3),fixed:v(f,3),dynamic:v(d,3),net:v(y,3),fixedDrop:v(f,7),dynamicDrop:v(d,7),netDrop:v(y,7),dynamicTop2Pct:100*(1-14*v(d,7)/(16*v(d,3))),sameTwoLowerBound:v(f,7)+v(d,7),bothDrop:v(b,7),fixedShareFloor:v(f,7)/v(b,7)*100};
}return out}
console.log(audit(require('fs').readFileSync('lab42/results/pairs.csv','utf8')))
```
