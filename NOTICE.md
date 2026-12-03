# NOTICE · 版权、致谢与第三方许可

Fate3in1
Copyright (C) 2026 CodePothunter and Fate3in1 contributors

This program is free software: you can redistribute it and/or modify it under the terms of the
GNU Affero General Public License version 3 as published by the Free Software Foundation
(see `LICENSE`). This program is distributed in the hope that it will be useful, but WITHOUT ANY
WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.

本项目整体以 **GNU AGPL-3.0-only** 发布。选择 AGPL 不是偏好，而是义务：本项目随附并依赖的
吠陀计算引擎、PyJHora 与 Swiss Ephemeris 均要求衍生作品以 AGPL（或兼容许可）发布。
**若你以网络服务形式向他人提供本项目（含修改版）的功能，AGPL 第 13 条要求你向这些用户提供对应源码。**

---

## 第三方组件

| 组件 | 版本 | 用途 | 许可 | 版权 | 随附方式 |
|---|---|---|---|---|---|
| [iztro](https://github.com/SylarLong/iztro) | 2.6.5 | 紫微斗数排盘 | MIT | © 2023 All Contributors (SylarLong 等) | npm 依赖（`engine/ziwei/package.json`），许可全文 `third_party_licenses/iztro-MIT.txt` |
| [lunar-python](https://github.com/6tail/lunar-python) | ≥1.4.9 | 农历、节气、八字、大运 | MIT | © 2020 6tail | pip 依赖，许可全文 `third_party_licenses/lunar-python-MIT.txt` |
| [vedic-astro-skills](https://github.com/CNWU16/vedic-astro-skills) · vedic-calculator | engine v1.2.8（commit `93ce179`, 2026-12-02） | 吠陀排盘引擎 | AGPL-3.0 | © 2026 CNWU16 及贡献者 | **源码随附**于 `skills/fate3in1/vendor/vedic-calculator/`（未修改；见该目录 `UPSTREAM.md`） |
| [PyJHora](https://github.com/naturalstupid/PyJHora) | 4.8.6 | 吠陀分盘、Shadbala、Ashtakavarga、Dasha | AGPL-3.0 | © Sundar Sundaresan | pip 依赖（由上游 setup_env.py 安装） |
| [Swiss Ephemeris](https://www.astro.com/swisseph/) / [pysweph](https://github.com/sailorfe/pysweph) | 2.10.3.x | 天文星历计算 | AGPL-3.0 或 Swiss Ephemeris Professional License（双许可，本项目选择 AGPL） | © 1997–2021 Astrodienst AG（作者 Dieter Koch、Alois Treindl） | pip 依赖；星历数据文件 `sepl_18.se1`/`semo_18.se1`/`seas_18.se1` 随附于 vendor 目录，许可声明 `third_party_licenses/swiss-ephemeris-LICENSE.txt` 与 `vendor/vedic-calculator/scripts/ephe/LICENSE-SwissEphemeris.txt` |
| pytz、timezonefinder、numpy 等 | — | 时区、数值 | MIT / BSD 等 | 各自作者 | pip 依赖 |

### 关于 vedic-astro-skills 的「指令文件商用限制」

上游仓库自 2026-06-25 起采用 AGPL-3.0，并对其 **SKILL.md、提示模板及 `resources/`、`references/` 目录下的指令文件**
另附商用限制声明（COMMERCIAL_NOTICE：个人非商业使用自由；未经书面授权不得用于向第三方提供商业服务）。

**本项目未复制上游的任何指令文件**：只随附了 `vedic-calculator/scripts/` 下的计算代码、星历数据与测试。
本项目的 `SKILL.md` 与 `reference/` 方法论文档均为独立撰写。若你另行安装上游的 vedic-* 技能配合本项目使用，
请自行遵守上游 COMMERCIAL_NOTICE。

### 原创部分的来源说明

- `scripts/shensha.py` 及八字关系标注逻辑源自同一作者的 DAOBaZi/fate 项目，随本项目以 AGPL-3.0 再发布。
- `reference/` 中带〔数据〕标注的结论来自同一作者 2024–2026 年三届盲测复盘（`reference/evidence.md`）。
- 命理学说（子平、紫微斗数、Parashari 等）属于公共领域的文化传统；本项目对其表述为独立撰写。

---

## 免责声明

本项目用于文化学习、研究与个人反思。任何输出都不构成医疗、法律、金融、心理或其他专业意见。
