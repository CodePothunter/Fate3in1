# -*- coding: utf-8 -*-
# Part of Fate3in1. Copyright (C) 2026 Fate3in1 contributors.
# SPDX-License-Identifier: AGPL-3.0-only
"""紫微斗数：组织采样日期并调用 engine/ziwei/ziwei_chart.js（iztro，MIT）。

口径：
  - 起盘用真太阳时（默认）的公历日期 + 时辰，iztro 内部换算农历
  - 年界默认正月初一（yearDivide=normal，紫微传统口径）；八字仍以立春为界——二者本就不同
  - 流年采样日取农历该年五月初一（必在该农历年内）；流月按农历月，每月取十五
  - 晚子时默认换日（dayDivide=forward，iztro ≥2.6.4 已修复换日不同步农历月年的问题）
"""
from __future__ import annotations

from datetime import date

from lunar_python import Lunar, LunarYear

from common import ZIWEI_JS, run_node


def _sd(sol) -> str:
    return "%d-%d-%d" % (sol.getYear(), sol.getMonth(), sol.getDay())


def year_sample(year: int) -> str:
    return _sd(Lunar.fromYmd(year, 5, 1).getSolar())


def lunar_months(year: int) -> list:
    """农历 year 年的各月：key、采样日、起止公历日。

    闰月拆成上下两半：iztro 以十五/十六为界，闰月前半归本月、后半归下月（FunctionalAstrolabe 的
    fixLeap 规则），只采样一次会把后半月标错宫。
    """
    out = []
    ms = [m for m in LunarYear.fromYear(year).getMonths() if m.getYear() == year]

    def solar(mo, day):
        s = Lunar.fromYmd(year, mo, day).getSolar()
        return date(s.getYear(), s.getMonth(), s.getDay())

    for i, m in enumerate(ms):
        mo = m.getMonth()                     # 闰月为负数
        first = solar(mo, 1)
        if i + 1 < len(ms):
            nxt = solar(ms[i + 1].getMonth(), 1)
        else:
            s2 = Lunar.fromYmd(year + 1, 1, 1).getSolar()
            nxt = date(s2.getYear(), s2.getMonth(), s2.getDay())
        if mo < 0:
            mid = solar(mo, 16)
            out.append({"key": "闰%d月上" % -mo, "date": _sd(Lunar.fromYmd(year, mo, 8).getSolar()),
                        "from": first.isoformat(), "to": mid.isoformat()})
            out.append({"key": "闰%d月下" % -mo, "date": _sd(Lunar.fromYmd(year, mo, 22).getSolar()),
                        "from": mid.isoformat(), "to": nxt.isoformat()})
            continue
        out.append({"key": "%d月" % mo, "date": _sd(Lunar.fromYmd(year, mo, min(15, m.getDayCount())).getSolar()),
                    "from": first.isoformat(), "to": nxt.isoformat()})
    return out


def chart(hyp, gender: str, years=(), month_year=None, year_divide="normal") -> dict:
    zt = hyp.zhi_time
    ti = 12 if zt.hour == 23 else (zt.hour + 1) // 2
    payload = {
        "date": "%d-%d-%d" % (zt.year, zt.month, zt.day), "cal": "solar", "timeIndex": ti,
        "gender": "男" if gender == "M" else "女",
        "yearDivide": year_divide, "horoscopeDivide": year_divide,
        "dayDivide": "forward" if hyp.zi_rule == "late_zi_next_day" else "current",
        "years": [{"year": y, "date": year_sample(y)} for y in years],
        "months": [],
    }
    months_meta = []
    if month_year:
        prev = [dict(m, prev=True) for m in lunar_months(month_year - 1)
                if m["to"] > "%04d-01-01" % month_year]           # 跨入本公历年的上一农历年末月
        months_meta = prev + lunar_months(month_year)
        payload["months"] = [{"key": m["key"], "date": m["date"]} for m in months_meta]
    out = run_node(ZIWEI_JS, payload)
    for m, meta in zip(out.get("months", []), months_meta):
        m["from"], m["to"], m["prev"] = meta["from"], meta["to"], meta.get("prev", False)
    out["input"] = payload
    return out
