# Changelog

## [Unreleased]

- 新增「紫占现场盘」（实验性）`scripts/zhan.py` + `reference/zhan.md`：以问事时辰起紫微盘占一件具体的事——天卦（来因宫）/ 人卦（命宫）/ 年月日时干四化；事关命主时 `--case` 并列其八字·紫微·吠陀此刻运限，否则单论
- 占事台账：`register` 封存预测与回访日（SHA-256 哈希链，绑定现场盘指纹）、`resolve` 回访、`stats` 命中率与逾期清单
- `render.ziwei_palace_table()`：十二宫表抽成公共函数，本命盘与现场盘共用

## [0.2.0] - 2026-12-03

面向普通用户的易用性改进。

- `chart.py quick`：一步出齐本命 + 过去 3 年→未来 5 年逐年时间线 + 今明两年流月（约 15 秒）
- `chart.py years`：候选年份三盘并排比较
- 出生地：内置城市表扩充到 133 个城市 + 40 个省份/国家；支持繁体、省名（回退省会并注明精度）；经用户同意可 `--geocode` 联网查询
- 接案只问 5 件事，附「口语时间对照」；对轨默认 3 道快速题、可跳过（多套盘时的区分题不可跳过）
- 输出「说人话」：结论先行、术语翻译、日历时间；报告正文写给命主，依据放进折叠附录
- `fusion.md` §0：合参是拼出一个人，不是投票
- `calibrate.py`：`decide()` 自动判定采信/继续/不可分；台账哈希链、回答封存、起盘指纹
- 修复：非 UTC+8 出生地的星运/胎元/命宫、夏令时下的钟表时口径、拨快空档时刻、紫微闰月后半月、时辰名被真太阳时改写

## [0.1.0] - 2026-12-03

首个版本。

- 三盘排盘：八字（lunar_python）、紫微（iztro 2.6.5，JSON 适配器）、吠陀（vendored vedic-calculator engine v1.2.8）
- 起盘假设：钟点误差 × 真太阳时/钟表时 × 夏令时读法 × 晚子换日，按盘面差异去重
- 逐年时间线与流月三盘：三盘各自边界；八字交运日、吠陀 AD 切换与慢行星换座日期
- 对轨台账：diff / register（SHA-256 封存）/ answer / score
- 方法论：workflow、calibration、fusion、timing、domains、guidance、evidence
- doctor：依赖体检 + 金标准盘回归

### 相对上一代工具链（DAOBaZi/fate 项目）的上游更新

- iztro 2.5.8 → 2.6.5：修复 `dayDivide: 'forward'` 下晚子时只换日、未同步农历月/年导致的混合命盘（iztro #314、#82）；修复中州派地盘/人盘身宫
- vedic-calculator engine v0.5（v6.1，MIT）→ v1.2.8（AGPL-3.0）：秒级瞬间、DST 处理、三级运 729 行、Chara Dasha、PD 15.7、节点分盘定位星等
