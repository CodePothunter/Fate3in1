#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Part of Fate3in1. Copyright (C) 2026 Fate3in1 contributors.
# SPDX-License-Identifier: AGPL-3.0-only
"""依赖体检 + 金标准盘回归。全部 ✅ 再开工；任何 ❌ 退出码 1。

金标准盘用于发现「静默排错」：依赖升级、星历缺失、口径被改，产物看起来照样正常，
只有和已知答案比对才能发现。期望值的核对方式（2026-12-03）：
  八字日柱/时干——纯算术独立核验（1900-01-01=甲戌日起算；五鼠遁定时干）；
  紫微命宫/五行局、吠陀上升/月亮/SAV/当前大运——与上一代工具链（iztro 2.5.8、
  vedic-calculator engine v0.5）交叉一致。二者同源于 iztro / Swiss Ephemeris，故后者是一致性而非独立性证据。
"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import VEDIC_DIR, VENV_DIR, ZIWEI_DIR, read_json, venv_python  # noqa: E402

OK, BAD = "✅", "❌"
results = []


def check(name, ok, detail="", fix=""):
    results.append(ok)
    print("%s %s%s" % (OK if ok else BAD, name, ("  — " + detail) if detail else ""))
    if not ok and fix:
        print("     修复：%s" % fix)


def main():
    py = venv_python()
    check("技能 venv", py is not None, VENV_DIR, "python %s" % os.path.join(HERE, "setup.py"))
    if py and os.path.realpath(sys.prefix) != os.path.realpath(VENV_DIR):
        os.execv(py, [py] + sys.argv)   # 余下检查在 venv 内进行

    check("Python 版本 3.8–3.13", (3, 8) <= sys.version_info[:2] <= (3, 13), sys.version.split()[0])
    try:
        import swisseph as swe
        check("pysweph", swe.version != "0.0.0", "swisseph %s" % swe.version, "重跑 setup.py")
    except Exception as e:
        check("pysweph", False, str(e), "重跑 setup.py")
    for mod in ("jhora", "lunar_python", "timezonefinder", "pytz"):
        try:
            __import__(mod)
            check(mod, True)
        except Exception as e:
            check(mod, False, str(e), "重跑 setup.py")
    try:
        import jhora
        ephe = os.path.join(os.path.dirname(jhora.__file__), "data", "ephe")
        n = len([f for f in os.listdir(ephe) if f.endswith(".se1")]) if os.path.isdir(ephe) else 0
        check("PyJHora 星历 .se1", n >= 3, "%d 个文件" % n, "重跑 setup.py（会从 vendor 复制星历）")
    except Exception:
        pass
    check("vendored 星历", all(os.path.isfile(os.path.join(VEDIC_DIR, "ephe", f))
                             for f in ("sepl_18.se1", "semo_18.se1", "seas_18.se1")), VEDIC_DIR)

    node = shutil.which("node")
    nv = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip() if node else ""
    check("Node.js >= 18", bool(node) and int(re.sub(r"[^0-9.]", "", nv).split(".")[0] or 0) >= 18, nv or "未找到")
    want = read_json(os.path.join(ZIWEI_DIR, "package.json"))["dependencies"]["iztro"]
    pj = os.path.join(ZIWEI_DIR, "node_modules", "iztro", "package.json")
    have = read_json(pj)["version"] if os.path.isfile(pj) else ""
    check("iztro %s" % want, have == want, "已装 %s" % (have or "无"), "cd %s && npm ci" % ZIWEI_DIR)

    # 金标准盘：1990-03-15 14:30 北京 男（真太阳时 14:05 未时）
    if all(results):
        try:
            golden()
        except Exception as e:
            check("金标准盘", False, repr(e))

    ok = all(results)
    print("\n%s" % ("全部通过，可以排盘。" if ok else "存在问题，修复前不要排盘。"))
    return 0 if ok else 1


def golden():
    from datetime import datetime, timezone
    import birth as BR
    import bazi as B
    import ziwei as Z
    import vedic as V
    b = BR.BirthInput(1990, 3, 15, 14, 30, "M", BR.resolve_place("北京"), uncertainty_min=0)
    hyps = BR.build_hypotheses(b, lagna_fn=lambda i: V.lagna_sign(i, b.place.lat, b.place.lon))
    check("金标准·假设数", len(hyps) == 1, str(len(hyps)))
    h = hyps[0]
    nat = B.natal(h.bj_time, h.zhi_time, "M")
    check("金标准·八字", nat["bazi"] == "庚午 己卯 己卯 辛未", nat["bazi"])
    check("金标准·交运", nat["dayun"][1]["ganzhi"] == "庚辰" and nat["dayun"][1]["start_year"] == 1997,
          "%s %s" % (nat["dayun"][1]["ganzhi"], nat["dayun"][1]["start_year"]))
    zw = Z.chart(h, "M", years=[2026])
    ming = next(p for p in zw["palaces"] if p["name"] == "命宫")
    check("金标准·紫微命宫", ming["stem"] + ming["branch"] == "甲申" and ming["major"][0]["name"] == "贪狼"
          and zw["meta"]["fiveElementsClass"] == "水二局",
          "%s%s %s %s" % (ming["stem"], ming["branch"], ming["major"][0]["name"], zw["meta"]["fiveElementsClass"]))
    check("金标准·紫微流年", zw["years"][0]["yearly"]["natalPalace"] == "夫妻宫", zw["years"][0]["yearly"]["natalPalace"])
    ch = V.full_chart(h, b.place, datetime(2026, 12, 3, tzinfo=timezone.utc))
    check("金标准·吠陀上升", ch["lagna"]["sign"] == "Cancer", ch["lagna"]["sign"])
    check("金标准·吠陀月亮", ch["planets"]["Moon"]["sign"] == "Libra", ch["planets"]["Moon"]["sign"])
    sav = sum(v["value"] for v in ch["sav_by_house"].values())
    check("金标准·SAV=337", sav == 337, str(sav))
    from datetime import date
    da = V.dasha_at(ch, date(2026, 12, 3))
    check("金标准·当前运", (da.get("md"), da.get("ad")) == ("Saturn", "Moon"), "%s/%s" % (da.get("md"), da.get("ad")))


if __name__ == "__main__":
    sys.exit(main())
