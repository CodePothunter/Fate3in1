---
name: fate3in1
description: 三盘合参咨询技能——由出生信息同时排出八字（子平）、紫微斗数、吠陀占星（Parashari）三套盘；先「对轨」（用命主已发生的经历预注册检验起盘与解读），再按 大运→流年→流月 三盘分层推演，最后结合命主现状给出有时间窗、可执行、带检验点的指导。当用户提供出生信息并询问运势、流年、事业、财运、婚恋、健康、迁移、择时决策，或提到 三盘合参、八字紫微吠陀、合参推演、对轨、命盘分析、印度占星/吠陀/Jyotish 结合八字紫微 时使用。Three-system (BaZi × Zi Wei Dou Shu × Vedic) consultation with pre-registered calibration against the querent's real life before forecasting.
license: AGPL-3.0-only (see LICENSE and NOTICE.md at the repository root)
---

# Fate3in1 · 三盘合参

> 三套盘是对同一个人的三个独立观测。**合参是拼出一个人，不是投票；冲突时找让三盘同时为真的人生；缺席不算反证。**
> 先对轨，后推演：没有经过命主真实经历检验的盘，不拿来给人生建议。

`<SKILL>` 指本文件所在目录。脚本只出**事实**（排盘、运限、过运、差异表），不打分、不下断语；判断由你按 `reference/` 的规则做出。

---

## 0. 环境（每次会话第一步）

```bash
python <SKILL>/scripts/doctor.py
```

全部 ✅（含「金标准盘」回归）才可排盘。任何 `python3` 都可以作为启动器——脚本会自动切换到下面这个 Python 环境运行。

**运行环境要求**

| 依赖 | 版本 | 用途 |
|---|---|---|
| Python | 3.8–3.13（3.14 暂不支持） | 全部脚本 |
| pysweph、PyJHora==4.8.6、pytz、tzdata、timezonefinder、geopy 等 | 见 `vendor/vedic-calculator/requirements.txt` | 吠陀排盘 |
| lunar_python ≥ 1.4.9 | | 八字、农历 |
| Node.js ≥ 18 + iztro 2.6.5 | `engine/ziwei/package.json` | 紫微 |

**Python 环境放在哪**：脚本使用 `<SKILL>/.venv`；若设置了环境变量 `FATE3IN1_VENV`，则使用它指向的环境目录（任意 venv 或 conda 环境均可，只要装齐上表依赖）。

**怎么装**（未通过体检时按提示做其一）：
- `python <SKILL>/scripts/setup.py` —— 新建 `<SKILL>/.venv` 并装齐全部依赖（含 iztro），推荐；
- `python <SKILL>/scripts/setup.py --reuse-venv <已有环境目录>` —— 复用已有环境（软链为 `.venv`，补装 lunar_python）；
- 自行管理环境：按上表安装后设置 `FATE3IN1_VENV=<环境目录>`，并在 `engine/ziwei` 下 `npm ci`。注意 PyJHora 不自带星历文件，需把 `vendor/vedic-calculator/scripts/ephe/*.se1` 复制到 `jhora/data/ephe/`（`setup.py` 会自动做）。

> ⚠️ 排盘静默出错是最坏的失败：一个经度/时区错，三套盘全错而产物看起来正常。所以依赖缺失、地点无法定位、输入不合法时脚本**硬失败**，不要绕过。

## 1. 普通用户的标准对话（大多数会话就这样走）

1. **问 5 件事，一次一件**：想问什么、出生日期、出生时间、出生地、性别（口语时间怎么换算见 `templates/intake.md`）。
2. **一步起盘**：`chart.py quick`（约 15 秒），读 `natal_Hn.md` 开头的「起盘信息与可信度」。
3. **快速对轨 2–3 题**：「我先问你两三件过去的事，看看准不准」——先 `register` 预测再问；多套盘时必须做区分题（`reference/calibration.md` §0）。
4. **回答用户的问题**：结论先行、说人话、给日历时间段和能做的事（`reference/guidance.md` §4）。
5. **用户想要正式报告时**再按 `templates/report.md` 整理。

## 2. 五个阶段（细则见 `reference/workflow.md`）


| 阶段 | 做什么 | 用到 |
|---|---|---|
| 0 接案 | 出生数据 + 钟点来源与精度 + 现状 + 原始问题 | `templates/intake.md` |
| 1 起盘 | 展开起盘假设，读可信度 | `chart.py quick`（或 `natal`）→ `hypotheses.md`、`natal_Hn.md` |
| 2 对轨 | 预注册预测 → 问命主 → 记录命中 → 定盘/校准权重 | `calibrate.py diff/register/answer/score`，`reference/calibration.md` |
| 3 现状 | 把「此刻」落到三盘时间轴，与自述对照 | `chart.py timeline`、`chart.py months` |
| 4 推演 | 大运层→流年→流月，分领域取证、分级 | `reference/timing.md`、`domains.md`、`fusion.md` |
| 5 指导 | 六要素建议 + 边界 + 回访检验点 | `reference/guidance.md`、`templates/report.md` |

## 3. 命令速查

```bash
# 一步起盘（每个案例一个目录；产物与 birth.json 都在这里）：本命 + 过去3年→未来5年逐年 + 今明两年流月
python <SKILL>/scripts/chart.py quick --case cases/<名> --date 1990-03-15 --time 14:30 --uncertainty 10 \
    --gender M --place 北京            # 城市名/繁体/省名均可；或 --lat 39.90 --lon 116.40 --tz Asia/Shanghai
#   查不到的地方：征得用户同意后加 --geocode（地名发给 OpenStreetMap）
#   只要本命：把 quick 换成 natal
#   只知时辰：--zhi 午（子时写 早子/晚子）；农历：--lunar [--leap]；夏令时：--dst ask|on|off
#   流派口径：--zhi-basis tst|clock|both  --zi-rule late_zi_next_day|late_zi_same_day|both
#   紫微年界：--ziwei-year-divide normal(正月初一，默认)|exact(立春)

# 逐年 / 流月（多假设时加 --hyp Hn）
python <SKILL>/scripts/chart.py timeline --case cases/<名> --from 2015 --to 2031
python <SKILL>/scripts/chart.py months   --case cases/<名> --year 2027
python <SKILL>/scripts/chart.py years    --case cases/<名> --candidates "2027,2028,2029"   # 比较几个候选年份（如「哪年换工作好」）

# 对轨
python <SKILL>/scripts/calibrate.py diff --case cases/<名> --from 2008 --to 2025   # 多假设：找有区分力的年份
python <SKILL>/scripts/calibrate.py register --case cases/<名> --when 2018 --domain 迁移 \
    --question "2018 年前后，生活里有什么比较大的变化？" --predict "H1=迁移类变化，主动" --predict "H2=无明显变动"
python <SKILL>/scripts/calibrate.py answer --case cases/<名> --probe P1 --text "<命主原话>" --outcome H1=hit,H2=miss
python <SKILL>/scripts/calibrate.py score --case cases/<名>

# 吠陀三级运按月细查（完整 729 行 PD 在 structured_data 里）
python <SKILL>/vendor/vedic-calculator/scripts/dasha_query.py --file cases/<名>/vedic_H1_structured.md --month 2027-06
```

## 4. 硬规则（违反任何一条，结论作废重做）

1. **先写预测，后问命主**。对轨题必须先 `register` 再问；听完再补的「预测」不计分。
2. **不凭叙事选盘**。多个起盘假设只能由对轨区分题裁决；分不开就并列推演。
3. **缺席不是反证**。只有一盘支持 = 没加分，不是扣分；禁止用「不共振/没信号」排除可能性（`fusion.md` §3）。
4. **三盘各走各的边界**。八字立春/节、紫微正月初一/农历月/虚岁、吠陀精确运期——不硬对齐（`timing.md` §1）。
5. **自上而下**。流年、流月只能触发大运层与本命已有的主题。
6. **三盘先各自读完，再合参**。不要读完一盘再去另外两盘里「找印证」——那是锚定。
7. **星象锁大类，剧情由现状落地**；极端结论（死亡、重病、离婚、破产、官非）需 ≥2 盘硬信号，且只以风险 + 预防动作表述；**不预测死亡**。
8. **把握来自一致性，不来自自评**。关键结论做独立重复复核（`fusion.md` §6）。
9. **安全边界**：医疗/法律/金融转介专业人士；危机信号立即停止解盘并提供求助渠道（`guidance.md` §6）。

## 5. 读盘时的输入顺序（建议）

1. `natal_Hn.md` 的「〇、起盘信息与可信度」——先知道哪里不确定
2. 八字本命 → 紫微本命 → 吠陀本命：**各自**写下 3–5 条与问题相关的本命结论
3. `timeline`：十年层 → 年层，逐年三盘事实
4. `months`：只对推演出的关键年份展开
5. 合参分级 → 指导

## 6. 输出

- **聊天里**：结论先行、术语翻成白话、时间说成日历月份，一条回复最多 3 个要点（`reference/guidance.md` §4）。
- **正式报告**：按 `templates/report.md`——正文写给命主本人看，八字/紫微/吠陀依据放进折叠的「依据附录」。
- 每条建议都有：时间段、做什么、怎么判断在正轨上、不在正轨时怎么办；如实写出对轨命中情况与把握程度。

## 7. 计算口径与来源

| 系统 | 引擎 | 口径 |
|---|---|---|
| 八字 | lunar_python（MIT，6tail） | 年/月柱按节气瞬间（UTC+8），日/时柱按真太阳时（默认）；晚子换日；大运分钟级起运 |
| 紫微 | iztro 2.6.5（MIT，SylarLong） | 真太阳时日期+时辰；正月初一分年；全书派四化；dayDivide=forward |
| 吠陀 | vedic-calculator engine v1.2.8（AGPL-3.0，CNWU16/vedic-astro-skills）+ PyJHora + Swiss Ephemeris | True Chitra 岁差；整宫制；平交点；Vimshottari 三级运 |

完整致谢与许可见仓库根目录 `NOTICE.md`。方法论的数据来源与局限见 `reference/evidence.md`。
