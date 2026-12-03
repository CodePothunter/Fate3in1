# Vendored: vedic-calculator（来自 CNWU16/vedic-astro-skills）

| 项 | 值 |
|---|---|
| 上游仓库 | https://github.com/CNWU16/vedic-astro-skills |
| 上游路径 | `claude-code/skills/vedic-calculator/{scripts,tests,requirements.txt}` |
| commit | `93ce179de4835fc81db0dc0cba0f134986980b77`（2026-12-02） |
| engine 版本 | `ENGINE_VERSION = "v1.2.8"` |
| 许可 | GNU AGPL-3.0（`LICENSE` 为上游原文） |
| 修改 | **无**。文件逐字复制；仅新增本文件与 `scripts/ephe/LICENSE-SwissEphemeris.txt` |
| 未随附 | 上游 `SKILL.md`、`resources/`（受上游 COMMERCIAL_NOTICE 约束的指令文件）及其他 7 个 vedic-* 技能 |

## 更新步骤

```bash
git clone https://github.com/CNWU16/vedic-astro-skills.git /tmp/vas
rsync -a --delete --exclude ephe/LICENSE-SwissEphemeris.txt \
  /tmp/vas/claude-code/skills/vedic-calculator/scripts/ scripts/
rsync -a --delete /tmp/vas/claude-code/skills/vedic-calculator/tests/ tests/
cp /tmp/vas/LICENSE LICENSE
# 更新本文件的 commit / engine 版本，然后：
python ../../scripts/doctor.py     # 金标准盘必须仍然全部通过；不通过先查上游 CHANGELOG 的口径变化
```

> 上游 2026-06-25 之前（v6.1 及更早）为 MIT 许可；之后为 AGPL-3.0 + 指令文件商用限制。本目录随附的是 AGPL 版本。
