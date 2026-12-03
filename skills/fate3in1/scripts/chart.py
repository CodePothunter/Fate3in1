#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Part of Fate3in1. Copyright (C) 2026 Fate3in1 contributors.
# SPDX-License-Identifier: AGPL-3.0-only
"""Fate3in1 排盘入口：八字 × 紫微 × 吠陀，同一出生时刻、各自口径。

  natal     起盘：展开起盘假设，为每个假设写出三盘本命（含吠陀完整 structured_data）
  timeline  逐年时间线：大运/大限/MD → 流年，三盘并列事实
  months    某一年的流月：节气月 / 农历月 / PD + 过运

示例：
  python chart.py natal --case cases/demo --date 1990-03-15 --time 14:30 --uncertainty 10 \
      --gender M --place 北京
  python chart.py timeline --case cases/demo --hyp H1 --from 2008 --to 2032
  python chart.py months --case cases/demo --hyp H1 --year 2027
"""
import argparse
import glob
import hashlib
import json
import os
import re
import sys
from datetime import date, datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ChartError, die, ensure_venv, read_json, write_json, write_text  # noqa: E402

ensure_venv()

from lunar_python import Lunar  # noqa: E402

import bazi as B  # noqa: E402
import birth as BR  # noqa: E402
import render as R  # noqa: E402
import vedic as V  # noqa: E402
import ziwei as Z  # noqa: E402

MAX_FULL_HYP = 4


def _birth_from_args(a) -> BR.BirthInput:
    y, m, d = (int(x) for x in a.date.split("-"))
    if a.lunar:
        s = Lunar.fromYmd(y, -m if a.leap else m, d).getSolar()
        y, m, d = s.getYear(), s.getMonth(), s.getDay()
    hour = minute = None
    if a.time:
        hour, minute = (int(x) for x in a.time.split(":"))
    place = BR.resolve_place(a.place or "", a.lat, a.lon, a.tz, geocode=getattr(a, "geocode", False))
    return BR.BirthInput(y=y, m=m, d=d, hour=hour, minute=minute or 0, gender=a.gender, place=place,
                         uncertainty_min=a.uncertainty, zhi_only=a.zhi, zhi_basis=a.zhi_basis,
                         dst=a.dst, zi_rule=a.zi_rule)


def _save_birth(case, a, b):
    rec = {k: getattr(a, k) for k in ("date", "lunar", "leap", "time", "zhi", "uncertainty", "gender",
                                     "place", "lat", "lon", "tz", "dst", "zhi_basis", "zi_rule", "label", "geocode",
                                     "ziwei_year_divide")}
    rec["resolved"] = {"solar_date": "%04d-%02d-%02d" % (b.y, b.m, b.d), "lat": b.place.lat,
                       "lon": b.place.lon, "tz": b.place.tz, "place_source": b.place.source}
    write_json(os.path.join(case, "birth.json"), rec)


def _load_birth(case):
    p = os.path.join(case, "birth.json")
    if not os.path.isfile(p):
        die("案例目录里没有 birth.json，先跑 natal 或 quick：%s" % case)
    rec = read_json(p)
    res = rec.get("resolved") or {}
    if rec.get("geocode") and res:          # 复用已查到的坐标，不再联网
        rec.update(lat=res["lat"], lon=res["lon"], tz=res["tz"], geocode=False)
    ns = argparse.Namespace(**rec)
    return ns, _birth_from_args(ns)


def fingerprint(b, h) -> str:
    """同一套盘（同出生地/性别、同四柱口径、同上升、同夏令时读法）指纹相同，与编号无关。"""
    body = [b.gender, round(b.place.lat, 4), round(b.place.lon, 4), b.place.tz, h.zhi_basis, h.dst_reading]
    body += list(h.key())
    return hashlib.sha256(json.dumps(body, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def _hypotheses(b, case=None):
    """展开起盘假设；若案例目录已有 hypotheses.json，指纹相同者沿用原编号（对轨台账靠编号+指纹挂钩）。"""
    hyps = BR.build_hypotheses(b, lagna_fn=lambda inst: V.lagna_detail(inst, b.place.lat, b.place.lon))
    for h in hyps:
        h.fingerprint = fingerprint(b, h)
    old = {}
    p = os.path.join(case, "hypotheses.json") if case else ""
    if p and os.path.isfile(p):
        old = {x["fingerprint"]: x["id"] for x in read_json(p)}
    used = set(old.values())
    nxt = max([int(i[1:]) for i in used] + [0]) + 1
    for h in hyps:
        if h.fingerprint in old:
            h.id = old[h.fingerprint]
        else:
            h.id = "H%d" % nxt
            nxt += 1
    hyps.sort(key=lambda h: int(h.id[1:]))
    return hyps


def _pick(hyps, hid):
    if hid is None:
        if len(hyps) == 1:
            return hyps[0]
        die("存在 %d 个起盘假设，请用 --hyp 指定（见 hypotheses.md）" % len(hyps))
    for h in hyps:
        if h.id == hid:
            return h
    die("无此假设：%s（可选 %s）" % (hid, ", ".join(h.id for h in hyps)))


def _as_of(a):
    return date.fromisoformat(a.as_of) if a.as_of else date.today()


def _hyp_table(label, b, hyps):
    o = ["# 起盘假设 · %s" % label, "",
         "同一个人在出生时间不确定范围内可能对应的不同盘面。**不得凭叙事挑盘**——"
         "用对轨流程（reference/calibration.md）以命主真实经历裁决。", "",
         "| 假设 | 钟点窗口 | 八字（年月柱·日时柱） | 紫微排盘日·时辰 | 吠陀上升 | 说明 |",
         "|---|---|---|---|---|---|"]
    for h in hyps:
        nat = B.natal(h.bj_time, h.zhi_time, b.gender, h.zi_rule)
        o.append("| %s | %s–%s | %s | %s %s时 | %s(%s) | %s |" % (
            h.id, h.window[0], h.window[1], nat["bazi"], h.zhi_time.strftime("%Y-%m-%d"), h.zhi,
            h.lagna, V.SIGN_CN.get(h.lagna, ""), "；".join(h.notes)))
    return "\n".join(o) + "\n"


def cmd_natal(a):
    case = a.case
    b = _birth_from_args(a)
    a.label = a.label or os.path.basename(os.path.normpath(case))
    hyps = _hypotheses(b, case)
    _save_birth(case, a, b)
    write_text(os.path.join(case, "hypotheses.md"), _hyp_table(a.label, b, hyps))
    write_json(os.path.join(case, "hypotheses.json"),
               [{"id": h.id, "fingerprint": h.fingerprint, "zhi": h.zhi, "lagna": h.lagna,
                 "window": list(h.window), "notes": h.notes} for h in hyps])
    live = {h.id for h in hyps}
    for f in glob.glob(os.path.join(case, "*_H*.*")):
        m = re.search(r"_(H\d+)[_.]", os.path.basename(f))
        if m and m.group(1) not in live:
            os.remove(f)
            print("已移除过期产物（该假设不再存在）：%s" % os.path.basename(f))
    print("起盘假设 %d 个 → %s" % (len(hyps), os.path.join(case, "hypotheses.md")))
    if len(hyps) > MAX_FULL_HYP and not a.hyp:
        print("假设过多（>%d），未展开完整盘。先用对轨问题缩小范围，再用 --hyp 逐个展开。" % MAX_FULL_HYP)
        return 3
    as_of = _as_of(a)
    as_of_dt = datetime(as_of.year, as_of.month, as_of.day, 12, tzinfo=timezone.utc)
    targets = [h for h in hyps if (not a.hyp or h.id in a.hyp.split(","))]
    for h in targets:
        nat = B.natal(h.bj_time, h.zhi_time, b.gender, h.zi_rule)
        zw = Z.chart(h, b.gender, year_divide=a.ziwei_year_divide)
        ch = V.full_chart(h, b.place, as_of_dt)
        vs = V.summary(ch)
        now = V.dasha_at(ch, as_of)
        sname = "vedic_%s_structured.md" % h.id
        precision = "±%d分钟" % b.uncertainty_min if not b.zhi_only else "时辰(2小时)"
        write_text(os.path.join(case, sname),
                   V.structured_markdown(ch, h, b.place, "男" if b.gender == "M" else "女", precision))
        md = R.natal_md(a.label, b, h, nat, zw, vs, as_of, now, sname)
        write_text(os.path.join(case, "natal_%s.md" % h.id), md)
        raw = {"hypothesis": h.to_dict(), "bazi": {k: v for k, v in nat.items() if not k.startswith("_")},
               "ziwei": zw, "vedic": vs}
        write_json(os.path.join(case, "natal_%s.json" % h.id), raw)
        print("%s → natal_%s.md（%d 字）" % (h.id, h.id, len(md)))
    return 0


def cmd_quick(a):
    """一步出齐：本命 + 过去 N 年到未来 M 年的逐年时间线 + 今明两年流月。"""
    rc = cmd_natal(a)
    if rc:
        return rc
    as_of = _as_of(a)
    hyps = read_json(os.path.join(a.case, "hypotheses.json"))
    made = []
    for h in hyps:
        for fn, extra in ((cmd_timeline, dict(year_from=as_of.year - a.past, year_to=as_of.year + a.future)),
                          (cmd_months, dict(year=as_of.year)), (cmd_months, dict(year=as_of.year + 1))):
            ns = argparse.Namespace(case=a.case, hyp=h["id"], as_of=a.as_of, **extra)
            fn(ns)
        made.append(h["id"])
    print("\n完成。起盘假设：%s（见 hypotheses.md）。" % "、".join(made))
    print("下一步：先读 natal_Hn.md 的「〇、起盘信息与可信度」，再读 timeline / months。")
    return 0


def cmd_timeline(a):
    ns, b = _load_birth(a.case)
    hyps = _hypotheses(b, a.case)
    h = _pick(hyps, a.hyp)
    y0, y1 = a.year_from, a.year_to
    if y1 < y0 or y1 - y0 > 60:
        die("年份范围不合法：%d–%d（最多 60 年）" % (y0, y1))
    years = list(range(y0, y1 + 1))
    nat = B.natal(h.bj_time, h.zhi_time, b.gender, h.zi_rule)
    rows = {y: B.liunian(nat, y) for y in years}
    zw = Z.chart(h, b.gender, years=years, year_divide=ns.__dict__.get("ziwei_year_divide", "normal"))
    as_of = _as_of(a)
    ch = V.full_chart(h, b.place, datetime(as_of.year, as_of.month, as_of.day, 12, tzinfo=timezone.utc))
    md = R.timeline_md(ns.label, h, nat, zw, ch, years, rows)
    out = os.path.join(a.case, "timeline_%s_%d-%d.md" % (h.id, y0, y1))
    write_text(out, md)
    print("→ %s（%d 字）" % (out, len(md)))
    return 0


def _parse_candidates(spec, birth_year):
    """'2003,2005,2008' 或 '33-42,53-62'（虚岁区间）或 '1965:4'（年:虚岁混写取年）。返回 [(标签, [年...])]。"""
    out = []
    for item in [x.strip() for x in spec.split(",") if x.strip()]:
        nums = [int(n) for n in re.findall(r"\d+", item)]
        if not nums:
            raise ValueError("无法解析候选项：%s" % item)
        if nums[0] >= 1000:                       # 公历年（可带区间 2011-2012）
            ys = list(range(nums[0], (nums[1] if len(nums) > 1 and nums[1] >= 1000 else nums[0]) + 1))
        else:                                      # 虚岁或虚岁区间 → 公历年
            a0 = nums[0]
            a1 = nums[1] if len(nums) > 1 else a0
            ys = list(range(birth_year + a0 - 1, birth_year + a1))
        out.append((item, ys))
    return out


def cmd_years(a):
    """候选年并排对照：应期题必须把每个候选放在同一张表里平等比较。"""
    ns, b = _load_birth(a.case)
    hyps = _hypotheses(b, a.case)
    targets = [h for h in hyps if not a.hyp or h.id in a.hyp.split(",")]
    cands = _parse_candidates(a.candidates, b.y)
    years = sorted({y for _l, ys in cands for y in ys})
    as_of = _as_of(a)
    yd = getattr(ns, "ziwei_year_divide", None) or "normal"
    o = ["# 候选年三盘对照 · %s" % ns.label, "",
         "候选：%s。每个候选都要逐行比较；某行无信号是零信息，不是反证（fusion.md §3）。" % a.candidates, ""]
    for h in targets:
        nat = B.natal(h.bj_time, h.zhi_time, b.gender, h.zi_rule)
        zw = Z.chart(h, b.gender, years=years, year_divide=yd)
        zy = {y["year"]: y for y in zw["years"]}
        ch = V.full_chart(h, b.place, datetime(as_of.year, as_of.month, as_of.day, 12, tzinfo=timezone.utc))
        o.append("## 起盘假设 %s（%s时 · 上升 %s）" % (h.id, h.zhi, V.SIGN_CN.get(h.lagna, h.lagna)))
        o.append("")
        for label, ys in cands:
            o.append("### 候选「%s」%s" % (label, ("（%d–%d）" % (ys[0], ys[-1])) if len(ys) > 1 else ""))
            o.append("")
            o.append("| 年 | 虚岁 | 八字 大运·流年（干/支十神）· 对原局 · 岁运 | 紫微 大限命宫 · 流年命宫 · 流年禄/忌落宫 | 吠陀 MD/AD · 土星/木星宫(升/月) |")
            o.append("|---|---|---|---|---|")
            for y in ys:
                r = B.liunian(nat, y)
                z = zy[y]
                lu = next(m["palace"] for m in z["yearly"]["mutagen"] if m["mutagen"] == "禄")
                ji = next(m["palace"] for m in z["yearly"]["mutagen"] if m["mutagen"] == "忌")
                dji = next(m["palace"] for m in z["decadal"]["mutagen"] if m["mutagen"] == "忌")
                da = V.dasha_at(ch, date(y, 7, 1))
                tr = V.transit_at(ch, date(y, 7, 1), ("Jupiter", "Saturn"))
                ads = V.periods_between(ch, date(y, 1, 1), date(y + 1, 1, 1), "ad")
                adtxt = "/".join(V.lord_info(ch, x["ad"]) for x in ads) if ads else "—"
                o.append("| %d | %d | %s%s·%s（%s/%s）· %s · %s | %s→%s（大限忌入%s）· 流年→%s · 禄入%s/忌入%s | %s · %s · 土%d/%d 木%d/%d%s |" % (
                    y, z["nominalAge"], r["dayun"] or "童限", ("⚑" + r["dayun_switch"][5:10]) if r["dayun_switch"] else "",
                    r["ganzhi"], r["gan_ss"], r["zhi_ss"], "、".join(r["natal_rel"]) or "—", r["vs_dayun"],
                    z["decadal"]["stem"] + z["decadal"]["branch"], z["decadal"]["natalPalace"], dji,
                    z["yearly"]["natalPalace"], lu, ji,
                    V.PLANET_CN.get(da.get("md"), "?"), adtxt,
                    tr["Saturn"]["h_lagna"], tr["Saturn"]["h_moon"], tr["Jupiter"]["h_lagna"], tr["Jupiter"]["h_moon"],
                    (" · SadeSati" if tr["sade_sati"] else "")))
            o.append("")
    out = os.path.join(a.case, "years_%s.md" % re.sub(r"[^0-9A-Za-z_-]+", "_", a.candidates)[:60])
    write_text(out, "\n".join(o) + "\n")
    print("→ %s" % out)
    print("\n".join(o))
    return 0


def cmd_months(a):
    ns, b = _load_birth(a.case)
    hyps = _hypotheses(b, a.case)
    h = _pick(hyps, a.hyp)
    nat = B.natal(h.bj_time, h.zhi_time, b.gender, h.zi_rule)
    ly = [dict(r, prev=True) for r in B.liuyue(nat, a.year - 1)
          if r["to"] > "%04d-01-01" % a.year] + B.liuyue(nat, a.year)
    ln = B.liunian(nat, a.year)
    zw = Z.chart(h, b.gender, month_year=a.year, year_divide=ns.__dict__.get("ziwei_year_divide", "normal"))
    as_of = _as_of(a)
    ch = V.full_chart(h, b.place, datetime(as_of.year, as_of.month, as_of.day, 12, tzinfo=timezone.utc))
    md = R.months_md(ns.label, h, a.year, ly, zw, ch, ln)
    out = os.path.join(a.case, "months_%s_%d.md" % (h.id, a.year))
    write_text(out, md)
    print("→ %s（%d 字）" % (out, len(md)))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def birth_args(n):
        n.add_argument("--case", required=True, help="案例目录（产物与 birth.json 存这里）")
        n.add_argument("--label", default=None)
        n.add_argument("--date", required=True, help="出生日期 YYYY-MM-DD（公历；加 --lunar 则为农历）")
        n.add_argument("--lunar", action="store_true")
        n.add_argument("--leap", action="store_true", help="农历闰月")
        n.add_argument("--time", default=None, help="出生钟点 HH:MM（当地钟表时）")
        n.add_argument("--zhi", default=None, help="只知道时辰：丑…亥 单字，子时须写 早子 或 晚子")
        n.add_argument("--uncertainty", type=int, default=10, help="钟点精度 ±分钟（默认 10）")
        n.add_argument("--gender", choices=["M", "F"], required=True)
        n.add_argument("--place", default="")
        n.add_argument("--lat", type=float, default=None)
        n.add_argument("--lon", type=float, default=None)
        n.add_argument("--tz", default=None, help="IANA 时区名，如 Asia/Shanghai")
        n.add_argument("--dst", choices=["ask", "on", "off"], default="ask",
                       help="夏令时期间：ask=两种读法都展开（默认）；on=登记钟点是夏令时；off=登记钟点是标准时")
        n.add_argument("--zhi-basis", dest="zhi_basis", choices=["tst", "clock", "both"], default="tst",
                       help="八字日时柱与紫微时辰口径：真太阳时(默认)/钟表时/两者都展开")
        n.add_argument("--zi-rule", dest="zi_rule", choices=["late_zi_next_day", "late_zi_same_day", "both"],
                       default="late_zi_next_day", help="晚子时日柱是否换日")
        n.add_argument("--ziwei-year-divide", dest="ziwei_year_divide", choices=["normal", "exact"], default="normal",
                       help="紫微年界：normal=正月初一(默认) / exact=立春")
        n.add_argument("--hyp", default=None, help="只展开指定假设，逗号分隔")
        n.add_argument("--as-of", dest="as_of", default=None, help="判断“当前运限”的基准日，默认今天")
        n.add_argument("--geocode", action="store_true",
                       help="内置城市表找不到时联网查询经纬度（地名会发送给 OpenStreetMap；须经用户同意）")

    n = sub.add_parser("natal", help="起盘并输出三盘本命")
    birth_args(n)
    n.set_defaults(func=cmd_natal)

    q = sub.add_parser("quick", help="一步出齐：本命 + 逐年时间线（过去 3 年→未来 5 年）+ 今明两年流月")
    birth_args(q)
    q.add_argument("--past", type=int, default=3)
    q.add_argument("--future", type=int, default=5)
    q.set_defaults(func=cmd_quick)

    t = sub.add_parser("timeline", help="逐年三盘时间线")
    t.add_argument("--case", required=True)
    t.add_argument("--hyp", default=None)
    t.add_argument("--from", dest="year_from", type=int, required=True)
    t.add_argument("--to", dest="year_to", type=int, required=True)
    t.add_argument("--as-of", dest="as_of", default=None)
    t.set_defaults(func=cmd_timeline)

    y = sub.add_parser("years", help="应期题：候选年/虚岁区间三盘并排对照")
    y.add_argument("--case", required=True)
    y.add_argument("--hyp", default=None, help="默认全部假设")
    y.add_argument("--candidates", required=True, help="如 2003,2005,2008,2011 或 33-42,53-62（虚岁）")
    y.add_argument("--as-of", dest="as_of", default=None)
    y.set_defaults(func=cmd_years)

    m = sub.add_parser("months", help="某年流月三盘")
    m.add_argument("--case", required=True)
    m.add_argument("--hyp", default=None)
    m.add_argument("--year", type=int, required=True)
    m.add_argument("--as-of", dest="as_of", default=None)
    m.set_defaults(func=cmd_months)

    a = ap.parse_args(argv)
    try:
        return a.func(a)
    except ChartError as e:
        die(str(e))
    except ValueError as e:
        die(str(e), doctor_hint=False)


if __name__ == "__main__":
    sys.exit(main())
