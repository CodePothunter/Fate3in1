<p align="center">
  <img src="assets/hero.gif" alt="三条命运波澜（八字、紫微、吠陀）交织汇聚成一点，化作一条人生轨迹" width="100%">
</p>

<h1 align="center">Fate3in1 · 三盘合参</h1>
<p align="center"><b>八字 × 紫微斗数 × 吠陀占星</b> —— 先对轨，后推演</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0-blue" alt="License: AGPL-3.0"></a>
  <img src="https://img.shields.io/badge/Agent%20Skill-SKILL.md-8A63D2" alt="Agent Skill (SKILL.md)">
  <img src="https://img.shields.io/badge/works%20with-Claude%20Code%20%7C%20Codex%20%7C%20any%20agent-555555" alt="Works with Claude Code, Codex and any agent">
  <img src="https://img.shields.io/badge/python-3.8–3.13-3776AB" alt="Python 3.8–3.13">
  <img src="https://img.shields.io/badge/node-%E2%89%A518-339933" alt="Node ≥18">
  <img src="https://img.shields.io/badge/tests-45%20passing-brightgreen" alt="45 tests passing">
  <a href="#-实测成绩"><img src="https://img.shields.io/badge/%E5%A4%A7%E8%B5%9B%E7%9C%9F%E9%A2%98-2025%20%E5%8D%B7%2029%2F40-c0392b" alt="大赛真题 2025 卷 29/40"></a>
</p>

<p align="center">
  <b>告诉它你的生日、时间和出生地，再说说你在纠结什么。<br>
  它会同时看八字、紫微、吠陀三套盘，先用你过去的经历核对一遍准不准，<br>
  再用大白话告诉你：接下来哪段时间适合做什么、要留意什么。</b>
</p>

<p align="center">
  <a href="#-安装">一句话安装</a> ·
  <a href="#-一次对话长什么样">对话示例</a> ·
  <a href="#-实测成绩">实测成绩</a> ·
  <a href="#-为什么要先问你过去的事">为什么先问过去</a> ·
  <a href="#-占一件具体的事实验性">占一件事</a> ·
  <a href="#-常见问题">常见问题</a> ·
  <a href="#-给开发者">给开发者</a> ·
  <a href="#english">English</a>
</p>

---

## ✨ 它能帮你做什么

- 💬 **用聊天的方式问**：不用懂命理术语，就像问一位懂行的朋友——「明年适合换工作吗？」「这两年感情会有变化吗？」
- 🔮 **三套盘一起看**：中国的八字和紫微斗数，加上印度的吠陀占星，同一时刻排出，彼此印证。
- 🎯 **先核对，再预测**：先问你两三件过去的事，看这套盘在你身上准不准，再谈未来——不准的地方会直接告诉你。
- 🗓️ **给日历时间，不给玄学黑话**：「2027 年 3–6 月适合主动争取」，而不是「癸卯流月官星透出」。
- ✅ **每条建议都能做**：做什么、什么时候做、怎么判断自己走在正轨上、不顺时怎么办。
- 🎲 **也能占一件具体的事**（实验性）：「这次面试能不能过？」——用你问事的时辰起一张紫微盘来看；事关你本人时，再对照你的三套盘。
- 🔒 **数据留在你电脑上**：排盘全部本地离线计算。

## 📊 实测成绩

用**全球算命师大赛**历年真题做盲测（题目与标准答案来自 [MingLi-Bench](https://github.com/DestinyLinker/MingLi-Bench)）。每个命例只给出生资料和选择题，由 agent 按本技能排盘作答；答题时不能接触答案，事后审计全部命令日志。作答模型是 Codex，每题单次作答，不用多数票、不做人工干预。

**2025 年卷**（40 题，与公开榜单同卷）：

| 参赛方 | 总分 | 去高去低 |
|---|:--:|:--:|
| **Fate3in1（本技能）** | **29/40（72.5%）** | **22/30** |
| 参赛者 Top-20 均值 | 20.75/40 | 16/30 |
| Tianfu Agent | 18/40 | 15/30 |
| Claude Opus 4.6 | 15/40 | 12/30 |
| Gemini 3.1 Pro / Doubao Seed 2.0 Pro | 15/40 | 11/30 |
| GPT-5.4 | 13/40 | 9/30 |

<sub>榜单数据来自 [mingli-quiz](https://github.com/BAOWEIDONG/mingli-quiz)。</sub>

**2022–2023 留出集**（14 个命例、70 题，本技能的任何规则都没在这两年题上调过）：**33/70（47.1%）**；同两年的人类冠军约为 40% 和 37.5%，随机为 25%。

说实话的部分：

- 大赛判题规则（`reference/contest.md`）参考过 2024–2026 年的复盘，所以 2025 卷的 72.5% 偏乐观；**更能代表真实水平的是留出集的 47%**，而它同样高于当年冠军。
- 「哪一年发生某事」的年份题仍是短板，目前只在随机水平。我们逐条检验过教科书上的应期信号，都没有超过随机，所以没有把它们硬写成规则。数据与已证伪的做法见 [evidence.md](skills/fate3in1/reference/evidence.md)。
- 大赛的标准答案不等于你的人生。咨询时它照样先拿你过去的经历核对，再谈未来。

## 🚀 安装

### 最简单：一句话

对你的 AI 助手（Claude Code、Codex 或其他能跑命令的 agent）说：

```
安装这个skill：https://github.com/CodePothunter/Fate3in1
```

它会按下方「[给 AI agent 的安装说明](#-给-ai-agent-的安装说明)」自动完成下载、装依赖、自检和接入。

### 手动三步

它是标准的 `SKILL.md` 格式技能，**不绑定任何一个 AI 工具**：排盘脚本是普通的 Python + Node 程序，任何能读文件、能跑命令的 agent 都能用。

**① 下载并装环境**（需要 Python 3.8–3.13 和 Node.js 18+）

```bash
git clone https://github.com/CodePothunter/Fate3in1.git && cd Fate3in1
python skills/fate3in1/scripts/setup.py        # 安装依赖（约 600 MB，几分钟）
python skills/fate3in1/scripts/doctor.py       # 自检，全部 ✅ 就好了
```

**② 接入你用的 agent**（任选其一）

| 你用的工具 | 怎么接入 |
|---|---|
| Claude Code | `ln -s "$(pwd)/skills/fate3in1" ~/.claude/skills/fate3in1`（只在某个项目里用：放进该项目的 `.claude/skills/`） |
| OpenAI Codex CLI | `ln -s "$(pwd)/skills/fate3in1" ~/.codex/skills/fate3in1` |
| 其他支持 `SKILL.md` 技能的 agent | 把 `skills/fate3in1` 目录放进（或软链到）该工具的技能目录，具体位置见它的文档 |
| **任何 agent（通用）** | 不用安装，直接对它说：「请阅读 `/你的路径/Fate3in1/skills/fate3in1/SKILL.md`，按里面的流程帮我做三盘合参」 |

用软链而不是复制，`git pull` 更新后自动生效。

**③ 开始聊**：对你的 agent 说「用三盘合参帮我看看……」。

### 🤖 给 AI agent 的安装说明

> 如果你是被用户要求「安装这个 skill」的 AI agent，请按顺序执行，每步失败就停下来把错误告诉用户：

1. **检查前置**：`python3 --version`（需 3.8–3.13；若默认是 3.14，找 3.12/3.13）与 `node --version`（需 ≥ 18）。缺哪个就告诉用户需要先装哪个，不要擅自用系统包管理器安装。
2. **下载**：克隆到一个长期存放的位置（不要放临时目录），例如 `git clone https://github.com/CodePothunter/Fate3in1.git ~/Fate3in1`；已存在则 `git -C ~/Fate3in1 pull`。
3. **装依赖**：`python3 ~/Fate3in1/skills/fate3in1/scripts/setup.py`（会在技能目录内建 `.venv` 并安装 iztro，约 600 MB、需联网几分钟）。
4. **自检**：`python3 ~/Fate3in1/skills/fate3in1/scripts/doctor.py`，必须全部 ✅（含金标准盘）。
5. **接入你自己**：把 `~/Fate3in1/skills/fate3in1` 软链到你所在 harness 的技能目录——Claude Code 为 `~/.claude/skills/fate3in1`，Codex CLI 为 `~/.codex/skills/fate3in1`，其他工具按其文档；若你的 harness 没有技能目录，就记住 `~/Fate3in1/skills/fate3in1/SKILL.md` 的路径，用户提到三盘合参、八字、紫微、吠陀时先读它。
6. **告诉用户**：装在哪里、自检结果，以及怎么开始——「对我说：用三盘合参帮我看看……，然后告诉我你的出生日期、时间、地点和性别」。

## 📝 你只需要准备 5 件事

| | 说明 |
|---|---|
| **想问什么** | 越具体越好：「明年该不该换工作」比「看看运势」更好回答 |
| **出生日期** | 公历、农历都行 |
| **出生时间** | 越准越好；「下午两三点」「午时」「不记得了」也可以，它会按精度处理 |
| **出生地** | 写城市就行，繁体、省名也认得 |
| **性别** | |

## 💬 一次对话长什么样

> 以下为示意，实际措辞因人而异。

> **你**：用三盘合参帮我看看，明年适合换工作吗？
>
> **助手**：可以。先问几个基本信息——你的出生日期是？
>
> **你**：1990 年 3 月 15 日，下午两点半左右，北京出生，男。
>
> **助手**：好的，盘排好了。在谈明年之前，我先问你两件过去的事，看看这套盘在你身上准不准：2018 年前后，你的生活里有什么比较大的变化吗？
>
> **你**：那年换了城市，去上海工作了。
>
> **助手**：对上了。（……再问一件……）
>
> 那说回你的问题：**明年下半年（2027 年 7–12 月）是更好的窗口**，把握中等偏上。上半年更适合准备——把作品集更新好，约几位前同事聊聊行业机会。如果到 6 月底还没有任何面试邀约，说明外部窗口还没开，可以先在现岗位争取新项目……

## 🎯 为什么要先问你过去的事

<p align="center"><img src="assets/workflow.svg" alt="接案 → 起盘 → 对轨 → 现状 → 推演 → 指导，回访回到对轨" width="100%"></p>

三套盘里信息非常多，任何事情都能被「事后解释」。所以它会**先把对你过去某一年的判断写下来、封存好，再问你**——听完答案才说「我早就看出来了」的，一律不算数。

这一步还有两个好处：

- **出生时间不确定时，帮你选对盘**：差十几分钟可能就是另一张盘，它会出题把它们区分开；
- **知道哪类信号在你身上灵**：之后的判断更有分寸。

不想答也可以跳过，它会如实告诉你：没核对过，把握要降一档。

## 🧩 三套盘怎么一起看

**合参不是投票。** 三套盘是从三个角度看同一个人：八字擅长看格局层次，紫微擅长看人和事的性质，吠陀擅长把时间点定准。它不会数「几票赞成」，而是问「什么样的人生能让三套盘的说法同时成立」，把它们拼成一幅完整的画像。

另外，三套盘的「一年」并不是同一天开始的，它会各按各的算：

<p align="center"><img src="assets/boundaries.svg" alt="2026 年：八字立春 2/4、紫微正月初一 2/17、吠陀小运 3/1 换" width="100%"></p>

## 🎲 占一件具体的事（实验性）

有时候你想问的不是「这几年怎么样」，而是**眼前的一件事**：

> **你**：下个月的晋升答辩，能过吗？
>
> **助手**：我用你问这句话的时辰起一卦。……（看完）……能过，但第一轮大概率要补材料，12 月底前会有结果。这个判断我已经封存好了，到时候告诉我结果。

- **不用出生信息也能占**：用的是「起心动念的那个时辰」，紫微斗数里叫「紫占」。别人的事、新闻里的事也能问。
- **事关你本人时更进一步**：如果它已经给你排过三套盘，会同时看你此刻的大运、流年、流月，判断这件事放在你眼下的运里是顺势还是逆势。
- **先封存、到期回访**：每一卦的判断和回访日期都先封存，到期问你结果，记下命中与否。同一件事只占一次，不满意也不重起。
- **实话**：紫占是近人发展出来的用法，不是古法，各家说法不一；它在这里准不准**还没有数据**，正是靠一次次回访攒出来。请把它当作参考。

## ❓ 常见问题

<details><summary><b>不知道准确的出生时间怎么办？</b></summary>

说个大概就行（「下午两三点」「午时」）。它会把这个范围内可能的盘都排出来，再问你几件过去的事来区分。完全不记得也能看一部分，还可以做「生时校正」。
</details>

<details><summary><b>准吗？</b></summary>

它不承诺准，而是先在你身上**检验**准不准：对轨时对上几题、没对上几题，都会写进结果里。命理是文化传统和自我反思的工具，请把它当作参考，而不是定论。
</details>

<details><summary><b>会预测寿命、生死吗？</b></summary>

不会。它被明确禁止预测死亡和寿数；涉及健康、法律、钱的大事，会建议你找专业人士。
</details>

<details><summary><b>我的信息会被上传吗？</b></summary>

排盘全部在你电脑上离线完成，结果存在本地，不会进 Git（已被忽略）。只有一种例外：出生地很偏、内置城市表里查不到时，它会**先问你同意**，再把地名发给 OpenStreetMap 查经纬度。你和 AI 助手的对话本身，遵循你所用平台的隐私政策。
</details>

<details><summary><b>可以帮家人朋友看吗？</b></summary>

可以，但请先征得对方同意；涉及对方的部分，它只回答与你自己的决定相关的内容。
</details>

<details><summary><b>为什么是 AGPL？能商用吗？</b></summary>

内置的吠陀计算引擎、PyJHora 和 Swiss Ephemeris 都要求 AGPL。可以商用，但如果以网络服务形式提供给他人（包括修改版），需要公开对应源码。详见 [NOTICE.md](NOTICE.md)。
</details>

## 🛠 给开发者

<details>
<summary><b>命令行用法</b></summary>

```bash
S=skills/fate3in1/scripts
python $S/chart.py quick    --case cases/me --date 1990-03-15 --time 14:30 --uncertainty 10 --gender M --place 北京
python $S/chart.py timeline --case cases/me --from 2020 --to 2030      # 逐年三盘
python $S/chart.py months   --case cases/me --year 2027                # 流月三盘
python $S/chart.py years    --case cases/me --candidates "2027,2028"   # 候选年份并排比较
python $S/calibrate.py diff --case cases/me --from 2005 --to 2025      # 多套盘时：找能区分它们的年份
python $S/calibrate.py register --case cases/me --when 2018 --domain 迁移 \
    --question "2018 年前后生活里有什么大变化？" --predict "H1=迁移类变化" --predict "H2=无明显变动"
python $S/calibrate.py answer --case cases/me --probe P1 --text "那年去了上海" --outcome H1=hit,H2=miss
python $S/calibrate.py score --case cases/me                           # 采信 / 继续问 / 分不开
python $S/zhan.py cast --question "这次面试能不能过？" --place 上海 --gender F [--case cases/me]  # 紫占现场盘（实验性）
python $S/zhan.py register --dir cases/me/zhan --cast Z1 --predict "能过" --check-by 2026-12-31  # 先封存预测
python $S/zhan.py resolve  --dir cases/me/zhan --entry Q1 --outcome hit --text "过了"            # 到期回访
python $S/zhan.py stats    --dir cases/me/zhan                                                  # 命中率 + 逾期清单
```

只知时辰 `--zhi 午`（子时写 `早子`/`晚子`）· 农历 `--lunar [--leap]` · 夏令时 `--dst ask|on|off` · 经纬度 `--lat --lon --tz` · 查不到的地名 `--geocode`（需用户同意）
</details>

<details>
<summary><b>目录结构</b></summary>

```
Fate3in1/
├── skills/fate3in1/              ← 技能本体（软链到你所用 agent 的技能目录）
│   ├── SKILL.md                  入口：标准对话、阶段、命令、硬规则
│   ├── reference/                workflow · calibration · fusion · timing · domains · guidance · evidence · zhan
│   ├── templates/                intake（接案）· report（报告）
│   ├── scripts/                  chart · calibrate · zhan · doctor · setup + birth/bazi/ziwei/vedic/render
│   ├── engine/ziwei/             iztro 2.6.5 适配器（→ JSON）
│   └── vendor/vedic-calculator/  上游吠陀引擎 v1.2.8（AGPL，未修改）
├── tests/                        44 个单元/集成测试
├── assets/                       README 配图
└── LICENSE · NOTICE.md · third_party_licenses/
```
</details>

<details>
<summary><b>计算口径</b></summary>

| 系统 | 引擎 | 口径（可切换，或作为起盘假设展开） |
|---|---|---|
| 八字 | lunar_python | 年/月柱按节气瞬间（北京时间）；日/时柱按真太阳时；晚子换日；分钟级起运并给出交运日 |
| 紫微 | iztro 2.6.5 | 真太阳时日期 + 时辰；正月初一分年；全书派四化；宫干飞化、离心/向心自化、流曜；闰月按十五分半 |
| 吠陀 | vedic-calculator engine v1.2.8 + PyJHora 4.8.6 + Swiss Ephemeris | True Chitra 岁差；整宫制；平交点；MD/AD/PD；慢行星过运与换座日期 |

`doctor.py` 每次运行都会对一张「金标准盘」做回归：八字日柱/时干经纯算术独立核验；紫微、吠陀与上一代工具链交叉一致；星运、胎元、命宫与 lunar_python 在 4000 个随机时刻上逐一对拍。
</details>

## 🙏 致谢

[iztro](https://github.com/SylarLong/iztro)（MIT）· [lunar-python](https://github.com/6tail/lunar-python)（MIT）· [vedic-astro-skills](https://github.com/CNWU16/vedic-astro-skills)（AGPL-3.0）· [PyJHora](https://github.com/naturalstupid/PyJHora)（AGPL-3.0）· [Swiss Ephemeris](https://www.astro.com/swisseph/)（Astrodienst AG）· [pysweph](https://github.com/sailorfe/pysweph)。完整版权与许可见 [NOTICE.md](NOTICE.md)。

## ⚖️ 许可与边界

代码与文档以 **GNU AGPL-3.0-only** 发布。本项目用于文化学习、研究与个人反思，**不构成**医疗、法律、金融、心理等专业意见。

---

<a id="english"></a>
## English

**Fate3in1** is a harness-agnostic agent skill (standard `SKILL.md` format — works with Claude Code, Codex, or any agent that can read files and run commands) for everyday users who want a thoughtful reading from three traditions at once — Chinese **BaZi**, **Zi Wei Dou Shu**, and **Vedic Jyotish**.

- **Just chat**: give your birth date, time (approximate is fine), place and your question; no jargon needed.
- **Checks itself on you first**: before forecasting, it asks two or three questions about your past — with predictions sealed *before* you answer — so you can see how well the chart fits you.
- **Plain-language, calendar-based advice**: concrete time windows, what to do, how to tell you're on track, and what to do if not.
- **Ask about one specific event** (experimental): casts a Zi Wei chart for the double-hour in which you ask ("Zi Zhan"); if the matter concerns you, it is read alongside your three natal charts. Every prediction is sealed with a follow-up date and scored when the outcome is known — there is no accuracy data for this mode yet.
- **Benchmarked blind on real contest papers** (全球算命师大赛 questions, via MingLi-Bench): **29/40 on the 2025 paper** (Top-20 human contestants avg 20.75, Tianfu Agent 18, Claude Opus 4.6 15) and **47% on a 2022–2023 holdout** never used for tuning (human champions ~40% / 37.5%; chance 25%). Year-of-event questions remain at chance — see `reference/evidence.md`.
- **Private by default**: all charting runs locally and offline (online place lookup only with your consent).
- **One-step charting** for developers: `chart.py quick` produces natal charts, a year-by-year timeline and monthly views in ~15 seconds.

Install: `python skills/fate3in1/scripts/setup.py && python skills/fate3in1/scripts/doctor.py`, then symlink `skills/fate3in1` into your agent's skills directory (e.g. `~/.claude/skills/` or `~/.codex/skills/`) — or simply tell any agent to read `skills/fate3in1/SKILL.md` and follow it. License: **AGPL-3.0-only**. Not medical, legal, financial or psychological advice; never predicts death.
