#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Part of Fate3in1. Copyright (C) 2026 Fate3in1 contributors.
# SPDX-License-Identifier: AGPL-3.0-only
"""紫占 · 现场盘（实验性）：以「起心动念的那个时辰」起紫微盘，占一件具体的事。

  cast      起现场盘：天卦（来因宫）/ 人卦（命宫）/ 时间四化；事关命主时（--case）并列命主此刻的三盘运限
  register  封存对这次占事的预测与回访日（先封存，后告诉用户；SHA-256 哈希链）
  resolve   回访：记录实际结果（只能回访已封存、未回访的条目）
  stats     命中率汇总 + 逾期未回访清单

口径（详见 reference/zhan.md）：
  - 现场盘 = 问事时刻（起卦人所在地真太阳时）的年月日时辰排出的紫微盘，精度到时辰，不排大小限
  - 性别 = 起卦人（有这个心念的人）的性别
  - 事关命主本人的人生领域 → 加 --case 并列命主三盘此刻运限；事不关命主 → 单论现场盘
  紫占是近人发展出的用法，不是古法；本工具只出事实，命中与否靠回访数据说话。

示例：
  python zhan.py cast --question "这次面试能不能过？" --gender F --place 上海 --case cases/demo
  python zhan.py cast --question "这条新闻里的谈判能谈成吗？" --gender M --place 北京 --at "2026-12-03 21:40"
  python zhan.py register --dir cases/demo/zhan --cast Z1 --predict "能过，但要等第二轮" --check-by 2026-12-31
  python zhan.py resolve  --dir cases/demo/zhan --entry Q1 --outcome hit --text "12 月 20 日收到 offer"
  python zhan.py stats    --dir cases/demo/zhan
"""
import argparse
import hashlib
import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ChartError, die, ensure_venv, read_json, write_json, write_text  # noqa: E402

ensure_venv()

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

from lunar_python import Solar  # noqa: E402

import bazi as B  # noqa: E402
import birth as BR  # noqa: E402
import calibrate as K  # noqa: E402
import chart as C  # noqa: E402
import render as R  # noqa: E402
import vedic as V  # noqa: E402
import ziwei as Z  # noqa: E402

# 十干四化（全书派，与 engine/ziwei/ziwei_chart.js 的 MUT 一致）
MUT = {
    "甲": ["廉贞", "破军", "武曲", "太阳"], "乙": ["天机", "天梁", "紫微", "太阴"],
    "丙": ["天同", "天机", "文昌", "廉贞"], "丁": ["太阴", "天同", "天机", "巨门"],
    "戊": ["贪狼", "太阴", "右弼", "天机"], "己": ["武曲", "贪狼", "天梁", "文曲"],
    "庚": ["太阳", "武曲", "太阴", "天同"], "辛": ["巨门", "太阳", "文曲", "文昌"],
    "壬": ["天梁", "紫微", "左辅", "武曲"], "癸": ["破军", "巨门", "太阴", "贪狼"],
}
MK = ["禄", "权", "科", "忌"]
OUTCOMES = ("hit", "partial", "miss", "na")
OUTCOME_CN = {"hit": "命中", "partial": "部分", "miss": "未中", "na": "不适用"}


# ───────────────────────────── 时刻 ─────────────────────────────

_AT = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})[ T](\d{1,2}):(\d{2})(?::(\d{2}))?\s*(Z|[+-]\d{2}:?\d{2})?$")


def parse_moment(at, tz):
    """--at 解析为 UTC 瞬间。不给 = 命令执行时刻。

    当地钟点落在夏令时拨快空档或回拨重复段时硬失败——占事时刻错一个时辰，整张盘就换了。"""
    if not at or at == "now":
        return datetime.now(timezone.utc).replace(microsecond=0), "命令执行时刻（晚于起念，见 zhan.md §2）"
    m = _AT.match(at.strip())
    if not m:
        raise ValueError("--at 格式：YYYY-MM-DD HH:MM[:SS]（起卦人当地钟表时），可带 +08:00 或 Z")
    y, mo, d, h, mi = (int(x) for x in m.groups()[:5])
    naive = datetime(y, mo, d, h, mi, int(m.group(6) or 0))
    off = m.group(7)
    if off:
        if off == "Z":
            return naive.replace(tzinfo=timezone.utc), "用户给出的时刻（UTC）"
        sign = 1 if off[0] == "+" else -1
        hh, mm = int(off[1:3]), int(off[-2:])
        return (naive.replace(tzinfo=timezone(sign * timedelta(hours=hh, minutes=mm)))
                .astimezone(timezone.utc)), "用户给出的时刻（%s）" % off
    zi = ZoneInfo(tz)
    aware = naive.replace(tzinfo=zi)
    if aware.astimezone(timezone.utc).astimezone(zi).replace(tzinfo=None) != naive:
        raise ValueError("%s 在 %s 不存在（夏令时拨快空档）：请核对钟点，或用 +hh:mm 写明偏移" % (at, tz))
    if naive.replace(tzinfo=zi, fold=1).utcoffset() != aware.utcoffset():
        raise ValueError("%s 在 %s 出现两次（夏令时回拨）：请用 +hh:mm 写明是哪一次" % (at, tz))
    return aware.astimezone(timezone.utc), "用户给出的时刻（%s 当地钟表时）" % tz


NEAR_BOUNDARY_MIN = 10


def shichen_candidates(tst: datetime, moment_source: str) -> list:
    """返回要起盘的真太阳时列表：[主盘时刻, 备选时刻...]。

    问题：现场盘精度只到时辰，但「起念时刻」本身有误差——
      - 默认用命令执行时刻：它一定**晚于**用户起念（用户先打字发消息，agent 再起盘，差几十秒到几分钟）；
      - 用户自报的时刻：通常只到分钟，且记忆可能前后都偏；
      - 真太阳时算法本身约 ±0.5 分钟。
    离时辰边界很近时，真实时辰可能是相邻那个，整张盘（命宫、时系星、时干四化）都会变。

    口径（维护者定，2026-12-03）：**对称**——边界前后 NEAR_BOUNDARY_MIN 分钟内，不论时刻来源，
    都补一张相邻时辰的备选盘。最保守：宁可多给一张让解读者知道「这一卦时辰不稳」，也不默默只出一张。
    曾考虑过的另两种：按来源不对称（命令执行时刻只可能偏晚，只补上一时辰）、只警告不起备选（一念即定）。
    备选盘只供知悉、结论降一级，不得据此挑盘（zhan.md §2）。moment_source 保留，供日后按回访数据改口径。
    """
    pos = BR.minutes_to_zhi_boundary(tst)          # 距最近时辰边界的分钟数
    if pos >= NEAR_BOUNDARY_MIN:
        return [tst]
    m = (tst.hour * 60 + tst.minute + tst.second / 60.0 - 60) % 120   # 已进入当前时辰的分钟数
    alt = tst - timedelta(minutes=m + 1) if m < 60 else tst + timedelta(minutes=120 - m + 1)
    return [tst, alt]


# ───────────────────────────── 现场盘 ─────────────────────────────

def _palace_brief(p):
    return {"name": p["name"], "gz": p["stem"] + p["branch"], "branch": p["branch"],
            "major": [R._star(s) for s in p["major"]], "minor": [R._star(s) for s in p["minor"]],
            "adjective": p["adjective"], "fly": p["fly"], "surround": p["surround"]}


def time_mutagens(zw) -> list:
    """问事时刻 年/月/日/时 干四化落入现场盘何宫（《紫微斗数精成》四化飞星法：年月为过去，日时为现在与将来）。"""
    home = {}
    for p in zw["palaces"]:
        for s in p["major"] + p["minor"]:
            home[s["name"]] = p["name"]
    out = []
    for label, gz in zip(("年", "月", "日", "时"), zw["meta"]["chineseDate"].split(" ")):
        stem = gz[0]
        out.append({"pillar": label, "ganzhi": gz,
                    "mutagen": [{"mutagen": MK[i], "star": s, "palace": home.get(s, "不入盘")}
                                for i, s in enumerate(MUT[stem])]})
    return out


def scene_chart(tst: datetime, gender: str) -> dict:
    """以真太阳时 tst 起现场盘（晚子换日，正月初一分年），提炼天卦/人卦。"""
    zw = Z.chart(SimpleNamespace(zhi_time=tst, zi_rule="late_zi_next_day"), gender)
    origin = next(p for p in zw["palaces"] if p["isOrigin"])
    ming = next(p for p in zw["palaces"] if p["name"] == "命宫")
    nxt = next(p for p in zw["palaces"] if p["decadal"]["range"][0] == ming["decadal"]["range"][0] + 10)
    step = (nxt["index"] - ming["index"]) % 12
    return {
        "tst": tst.strftime("%Y-%m-%d %H:%M"), "shichen": BR.zhi_of(tst),
        "time_index": BR.ziwei_time_index(tst),
        "direction": "顺" if step == 1 else "逆",
        "heaven": _palace_brief(origin),                 # 天卦：来因宫
        "human": _palace_brief(ming),                    # 人卦：命宫
        "time_mutagens": time_mutagens(zw),
        "ziwei": zw,
    }


# ───────────────────────────── 命主此刻（事关命主时） ─────────────────────────────

def _pick_natal_hyp(case, hyps, hid):
    if hid:
        return C._pick(hyps, hid), "指定 %s" % hid
    led = K._load_ledger(case)
    t, problems = K.tally(led, K._current_hyps(case))
    v = K.decide(t)
    if v["verdict"] == "adopt" and v.get("hypothesis"):
        return C._pick(hyps, v["hypothesis"]), "对轨采信 %s（%s）" % (v["hypothesis"], v["reason"])
    if len(hyps) == 1:
        return hyps[0], "唯一起盘假设（对轨：%s）" % v["reason"]
    die("命主盘有 %d 个起盘假设且对轨未定盘（%s）。先对轨，或用 --hyp 指定并在解读中注明。"
        % (len(hyps), v["reason"]), doctor_hint=False)


def natal_now(case, hid, moment_utc, moment_tst, scene):
    """命主在问事时刻的三盘运限 + 现场盘天卦/人卦按地支叠到命主本命宫。只出事实。"""
    ns, b = C._load_birth(case)
    hyps = C._hypotheses(b, case)
    h, why = _pick_natal_hyp(case, hyps, hid)
    yd = getattr(ns, "ziwei_year_divide", None) or "normal"
    bj = moment_utc.astimezone(BR.CN_TZ).replace(tzinfo=None)
    d_bj = bj.date()

    # 八字：流年（立春界）、流月（节界）、流日（问事时刻日柱，真太阳时口径）
    nat = B.natal(h.bj_time, h.zhi_time, b.gender, h.zi_rule)
    by = d_bj.year if B.liunian(nat, d_bj.year)["from"] <= d_bj.isoformat() else d_bj.year - 1
    ln = B.liunian(nat, by)
    lm = next((r for r in B.liuyue(nat, by) if r["from"] <= d_bj.isoformat() < r["to"]), None)
    mom = B.natal(bj, moment_tst, b.gender)["_pillars_raw"]
    dg = nat["day_master"]
    day_g, day_z = mom[2]
    liuri = {"ganzhi": day_g + day_z, "gan_ss": B.shishen(dg, day_g), "zhi_ss": B.shishen_zhi(dg, day_z),
             "natal_rel": B.gan_relations(day_g, nat["_pillars_raw"]) + B.zhi_relations(day_z, nat["_pillars_raw"])}

    # 紫微：大限、流年、流月（农历月）
    lun = Solar.fromYmd(moment_tst.year, moment_tst.month, moment_tst.day).getLunar()
    ly = lun.getYear()
    zw = Z.chart(h, b.gender, years=[ly], month_year=ly, year_divide=yd)
    zy = zw["years"][0]
    dstr = moment_tst.date().isoformat()
    zm = next((m for m in zw["months"] if m["from"] <= dstr < m["to"]), None)
    natal_by_branch = {p["branch"]: p["name"] for p in zw["palaces"]}

    # 吠陀：三级运 + 过运
    as_of = moment_utc.date()
    ch = V.full_chart(h, b.place, datetime(as_of.year, as_of.month, as_of.day, 12, tzinfo=timezone.utc))
    da = V.dasha_at(ch, as_of)
    tr = V.transit_at(ch, as_of)
    return {
        "case": os.path.normpath(case), "label": ns.label, "hypothesis": h.id, "why": why,
        "bazi": {"dayun": ln["dayun"] or "童限", "liunian": ln, "liuyue": lm, "liuri": liuri, "natal": nat["bazi"]},
        "ziwei": {"decadal": zy["decadal"], "yearly": zy["yearly"], "monthly": zm["monthly"] if zm else None,
                  "month_key": zm["key"] if zm else "", "nominalAge": zy["nominalAge"]},
        "vedic": {"dasha": {k: (list(v) if isinstance(v, tuple) else v) for k, v in da.items()},
                  "dasha_txt": ("%s / %s / %s" % (V.lord_info(ch, da["md"]), V.lord_info(ch, da["ad"]),
                                                  V.PLANET_CN.get(da["pd"], "—"))) if da else "—",
                  "transit": tr},
        "overlay": {"heaven": natal_by_branch.get(scene["heaven"]["branch"], "?"),
                    "human": natal_by_branch.get(scene["human"]["branch"], "?")},
    }


# ───────────────────────────── 渲染 ─────────────────────────────

def _gua_lines(title, g):
    return ["- **%s**：%s（%s）主星 %s；辅星 %s" % (title, g["name"], g["gz"], R._j(g["major"], "，", "空宫"),
                                                R._j(g["minor"], "，")),
            "  - 宫干四化引动：%s" % R._mut(g["fly"]),
            "  - 三方四正：%s" % R._j(g["surround"], "/")]


def cast_md(rec) -> str:
    o = ["# 紫占现场盘 %s ·（实验性）" % rec["id"], "",
         "> 问：%s" % rec["question"], "",
         "## 〇、起盘信息与可信度", "",
         "- 起卦人：%s；所在地：%s（%.4f, %.4f；%s）" % (rec["gender_cn"], rec["place"]["name"], rec["place"]["lat"],
                                                   rec["place"]["lon"], rec["place"]["tz"]),
         "- 时刻来源：%s" % rec["moment_source"],
         "- 当地钟表时 %s；北京时间 %s；真太阳时 %s → **%s时**" % (
             rec["local_time"], rec["bj_time"], rec["charts"][0]["tst"], rec["charts"][0]["shichen"]),
         "- 关联：%s" % ("事关命主 → 并列命主三盘此刻运限（见 二）" if rec.get("natal") else "单论现场盘（事不关命主本人）")]
    for n in rec["notes"]:
        o.append("- ⚠️ %s" % n)
    o.append("")
    for i, c in enumerate(rec["charts"]):
        zw = c["ziwei"]
        o += [("## 一、现场盘（%s时 · 真太阳时 %s）" if i == 0 else
               "## 一·备选 %d、相邻时辰现场盘（%%s时 · 真太阳时 %%s）——仅供知悉，不得据此挑盘" % i)
              % (c["shichen"], c["tst"]), "",
              "- 农历 %s；干支(非节气) %s；五行局 %s；大限方向 %s" % (
                  zw["meta"]["lunarDate"], zw["meta"]["chineseDate"], zw["meta"]["fiveElementsClass"], c["direction"])]
        o += _gua_lines("天卦 · 来因宫（天意 / 大环境）", c["heaven"])
        o += _gua_lines("人卦 · 命宫（人在此局中的应对）", c["human"])
        o.append("- 时间四化（年月主过去，日时主现在与将来）：")
        for tm in c["time_mutagens"]:
            o.append("  - %s干 %s：%s" % (tm["pillar"], tm["ganzhi"], R._mut(tm["mutagen"])))
        o.append("")
        o += R.ziwei_palace_table(zw, decadal=False)
        o.append("")
    n = rec.get("natal")
    if n:
        bz, zw, vd = n["bazi"], n["ziwei"], n["vedic"]
        o += ["## 二、命主此刻（%s · 起盘假设 %s · %s）" % (n["label"], n["hypothesis"], n["why"]), "",
              "- 八字：原局 %s；大运 %s；流年 %s（%s/%s，对原局 %s）；流月 %s；流日 %s（%s/%s，对原局 %s）" % (
                  bz["natal"], bz["dayun"], bz["liunian"]["ganzhi"], bz["liunian"]["gan_ss"], bz["liunian"]["zhi_ss"],
                  R._j(bz["liunian"]["natal_rel"]),
                  ("%s（%s/%s，对原局 %s）" % (bz["liuyue"]["ganzhi"], bz["liuyue"]["gan_ss"], bz["liuyue"]["zhi_ss"],
                                        R._j(bz["liuyue"]["natal_rel"]))) if bz["liuyue"] else "—",
                  bz["liuri"]["ganzhi"], bz["liuri"]["gan_ss"], bz["liuri"]["zhi_ss"], R._j(bz["liuri"]["natal_rel"])),
              "- 紫微：虚岁 %s；大限 %s%s 在本命%s（大限四化 %s）；流年命宫在本命%s（流年四化 %s）%s" % (
                  zw["nominalAge"], zw["decadal"]["stem"], zw["decadal"]["branch"], zw["decadal"]["natalPalace"],
                  R._mut(zw["decadal"]["mutagen"]), zw["yearly"]["natalPalace"], R._mut(zw["yearly"]["mutagen"]),
                  ("；流月(%s)命宫在本命%s（流月四化 %s）" % (zw["month_key"], zw["monthly"]["natalPalace"],
                                                  R._mut(zw["monthly"]["mutagen"]))) if zw["monthly"] else ""),
              "- 吠陀：MD/AD/PD %s；过运（起上升/起月亮）%s%s" % (
                  vd["dasha_txt"],
                  "；".join("%s %s(%d/%d)%s" % (V.PLANET_CN[p], V.SIGN_CN[vd["transit"][p]["sign"]],
                                                vd["transit"][p]["h_lagna"], vd["transit"][p]["h_moon"],
                                                "逆" if vd["transit"][p]["retro"] else "")
                           for p in ("Jupiter", "Saturn", "Rahu", "Ketu", "Mars", "Sun")),
                  ("；Sade Sati %s" % vd["transit"]["sade_sati"]) if vd["transit"].get("sade_sati") else ""),
              "- 叠宫（地支对位，本技能的延伸用法，仅作参考）：天卦落命主本命%s；人卦落命主本命%s" % (
                  n["overlay"]["heaven"], n["overlay"]["human"]),
              ""]
    o += ["## 下一步", "",
          "1. 按 reference/zhan.md §4 取用神宫，§5 读天卦→人卦→时间四化%s；" % ("→ 命主三盘（§6）" if n else ""),
          "2. **先封存再告诉用户**：`zhan.py register --dir %s --cast %s --predict \"…\" --check-by YYYY-MM-DD`；"
          % (rec["dir"], rec["id"]),
          "3. 到期回访：`zhan.py resolve`。同一件事不重起（zhan.md §2）。", ""]
    return "\n".join(o)


# ───────────────────────────── cast ─────────────────────────────

def _fingerprint(rec) -> str:
    core = {k: rec[k] for k in ("id", "question", "instant_utc", "gender", "place")}
    core["charts"] = [(c["tst"], c["heaven"]["gz"], c["human"]["gz"]) for c in rec["charts"]]
    return hashlib.sha256(json.dumps(core, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _zdir(a):
    if a.dir:
        return a.dir
    return os.path.join(a.case, "zhan") if getattr(a, "case", None) else "zhan"


def _next_cast_id(d):
    ids = [int(m.group(1)) for f in (os.listdir(d) if os.path.isdir(d) else [])
           for m in [re.match(r"^Z(\d+)\.json$", f)] if m]
    return "Z%d" % (max(ids + [0]) + 1)


def cmd_cast(a):
    if not a.question.strip():
        die("不问不占：--question 必须写明所问之事", doctor_hint=False)
    gender = a.gender
    if not gender and a.case:
        gender = C._load_birth(a.case)[0].gender
    if gender not in ("M", "F"):
        die("--gender 必须给出起卦人（有这个心念的人）的性别 M/F；事关命主且由命主本人发问时可省略并加 --case",
            doctor_hint=False)
    place = BR.resolve_place(a.place or "", a.lat, a.lon, a.tz, geocode=a.geocode)
    inst, source = parse_moment(a.at, place.tz)
    tst = BR.true_solar_time(inst, place.lon)
    times = shichen_candidates(tst, source)
    charts = [scene_chart(t, gender) for t in times]
    notes = []
    if BR.minutes_to_zhi_boundary(tst) < 15:
        notes.append("真太阳时距时辰边界 %.0f 分钟：起念时刻的误差可能跨时辰%s" % (
            BR.minutes_to_zhi_boundary(tst), "，已附备选盘；只能以主盘为准，不得按吉凶挑盘" if len(charts) > 1 else ""))
    d = _zdir(a)
    os.makedirs(d, exist_ok=True)
    cid = _next_cast_id(d)
    loc = inst.astimezone(ZoneInfo(place.tz))
    rec = {
        "id": cid, "dir": d, "question": a.question.strip(), "gender": gender, "gender_cn": "男" if gender == "M" else "女",
        "place": {"name": place.name, "lat": place.lat, "lon": place.lon, "tz": place.tz, "source": place.source},
        "instant_utc": inst.isoformat(), "local_time": loc.strftime("%Y-%m-%d %H:%M:%S"),
        "bj_time": inst.astimezone(BR.CN_TZ).strftime("%Y-%m-%d %H:%M:%S"),
        "moment_source": source, "notes": notes, "charts": charts,
        "cast_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    if a.case:
        rec["natal"] = natal_now(a.case, a.hyp, inst, tst, charts[0])
    rec["sha256"] = _fingerprint(rec)
    write_json(os.path.join(d, "%s.json" % cid), rec)
    md = cast_md(rec)
    write_text(os.path.join(d, "%s.md" % cid), md)
    print("→ %s（%d 字）" % (os.path.join(d, "%s.md" % cid), len(md)))
    print("主盘：%s时；天卦 来因%s(%s)；人卦 命宫(%s)%s" % (
        charts[0]["shichen"], charts[0]["heaven"]["name"], charts[0]["heaven"]["gz"], charts[0]["human"]["gz"],
        "；含备选盘 %d 张" % (len(charts) - 1) if len(charts) > 1 else ""))
    return 0


# ───────────────────────────── ledger ─────────────────────────────

def _ledger(d):
    p = os.path.join(d, "ledger.json")
    return read_json(p) if os.path.isfile(p) else {"entries": []}


def _seal(e):
    return K._h({k: e.get(k) for k in ("id", "prev", "registered_at", "cast", "cast_sha", "question",
                                       "related", "prediction", "check_by")})


def _seal_res(e):
    return K._h({"entry": e["sha256"], "result": {k: e["result"][k] for k in ("recorded_at", "text", "outcome")}})


def verify(d, led) -> list:
    """哈希链 + 起盘封存校验。断链处及其后的条目作废。"""
    problems, prev, broken = [], K.GENESIS, False
    for i, e in enumerate(led["entries"], 1):
        eid = e.get("id", "Q?")
        if broken:
            problems.append("%s 位于断链之后：作废" % eid)
            continue
        if eid != "Q%d" % i or e.get("prev") != prev or _seal(e) != e.get("sha256"):
            problems.append("%s 哈希链断裂、编号不连续或预测被改动：该条及其后作废" % eid)
            broken = True
            continue
        prev = e["sha256"]
        cp = os.path.join(d, "%s.json" % e["cast"])
        if not os.path.isfile(cp) or _fingerprint(read_json(cp)) != e["cast_sha"]:
            problems.append("%s 对应的现场盘 %s 缺失或被改动：作废" % (eid, e["cast"]))
            continue
        r = e.get("result")
        if r:
            if r.get("sha256") != _seal_res(e):
                problems.append("%s 回访结果被改动：作废" % eid)
            elif r["recorded_at"] < e["registered_at"]:
                problems.append("%s 回访早于封存：作废" % eid)
    return problems


def cmd_register(a):
    d = _zdir(a)
    cp = os.path.join(d, "%s.json" % a.cast)
    if not os.path.isfile(cp):
        die("没有现场盘 %s（%s）：先 cast" % (a.cast, cp), doctor_hint=False)
    cast = read_json(cp)
    if _fingerprint(cast) != cast.get("sha256"):
        die("现场盘 %s 起盘后被改动，不能封存预测" % a.cast, doctor_hint=False)
    try:
        cb = date.fromisoformat(a.check_by)
    except ValueError:
        die("--check-by 必须是 YYYY-MM-DD", doctor_hint=False)
    if cb < datetime.fromisoformat(cast["instant_utc"]).date():
        die("--check-by 早于起盘日", doctor_hint=False)
    if not a.predict.strip():
        die("--predict 不能为空", doctor_hint=False)
    led = _ledger(d)
    e = {"id": "Q%d" % (len(led["entries"]) + 1), "prev": led["entries"][-1]["sha256"] if led["entries"] else K.GENESIS,
         "registered_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "cast": a.cast,
         "cast_sha": cast["sha256"], "question": cast["question"],
         "related": "命主" if cast.get("natal") else "单论", "prediction": a.predict.strip(),
         "check_by": cb.isoformat()}
    e["sha256"] = _seal(e)
    led["entries"].append(e)
    write_json(os.path.join(d, "ledger.json"), led)
    print("已封存 %s（现场盘 %s，回访日 %s）。链头：%s——建议把它写进给用户的回复里。" % (
        e["id"], a.cast, e["check_by"], e["sha256"][:16]))
    return 0


def cmd_resolve(a):
    d = _zdir(a)
    led = _ledger(d)
    e = next((x for x in led["entries"] if x["id"] == a.entry), None)
    if e is None:
        die("没有已封存的条目 %s——没有事前封存的预测不计分" % a.entry, doctor_hint=False)
    bad = [p for p in verify(d, led) if p.startswith(a.entry + " ")]
    if bad:
        die("；".join(bad), doctor_hint=False)
    if e.get("result"):
        die("%s 已回访，不得覆盖" % a.entry, doctor_hint=False)
    if a.outcome not in OUTCOMES:
        die("--outcome 取 %s" % "/".join(OUTCOMES), doctor_hint=False)
    e["result"] = {"recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   "text": a.text, "outcome": a.outcome}
    e["result"]["sha256"] = _seal_res(e)
    write_json(os.path.join(d, "ledger.json"), led)
    print("已回访 %s：%s" % (a.entry, OUTCOME_CN[a.outcome]))
    return 0


def tally(d, led, today=None):
    today = today or date.today()
    problems = verify(d, led)
    void = {p.split(" ")[0] for p in problems}
    t = {}
    overdue = []
    for e in led["entries"]:
        if e["id"] in void:
            continue
        r = e.get("result")
        if not r:
            if date.fromisoformat(e["check_by"]) < today:
                overdue.append(e)
            continue
        for k in (e["related"], "合计"):
            row = t.setdefault(k, {o: 0 for o in OUTCOMES})
            row[r["outcome"]] += 1
    return t, overdue, problems


def cmd_stats(a):
    d = _zdir(a)
    led = _ledger(d)
    t, overdue, problems = tally(d, led)
    o = ["# 紫占回访汇总 · %s" % d, "",
         "- 封存 %d 条；链头 `%s`" % (len(led["entries"]), (led["entries"][-1]["sha256"][:16] if led["entries"] else "—"))]
    o += ["- ⚠️ %s" % p for p in problems]
    o += ["", "| 类别 | 命中 | 部分 | 未中 | 不适用 | 命中率（部分计半，不含不适用） |", "|---|---|---|---|---|---|"]
    for k in ("命主", "单论", "合计"):
        r = t.get(k)
        if not r:
            continue
        n = r["hit"] + r["partial"] + r["miss"]
        o.append("| %s | %d | %d | %d | %d | %s |" % (k, r["hit"], r["partial"], r["miss"], r["na"],
                                                     ("%.0f%%（n=%d）" % (100.0 * (r["hit"] + 0.5 * r["partial"]) / n, n))
                                                     if n else "—"))
    o += ["", "样本少于 30 条时命中率只作记录，不作结论（evidence.md §4）。", ""]
    if overdue:
        o += ["## 逾期未回访", ""]
        o += ["- **%s** [%s·回访日 %s] %s → 预测：%s" % (e["id"], e["related"], e["check_by"], e["question"],
                                                   e["prediction"]) for e in overdue]
        o.append("")
    text = "\n".join(o) + "\n"
    write_text(os.path.join(d, "stats.md"), text)
    print(text)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("cast", help="起现场盘")
    c.add_argument("--question", required=True, help="所问之事（原话）")
    c.add_argument("--gender", choices=["M", "F"], default=None, help="起卦人性别；--case 且命主本人发问时可省略")
    c.add_argument("--place", default="", help="起卦人此刻所在地（不是出生地）")
    c.add_argument("--lat", type=float, default=None)
    c.add_argument("--lon", type=float, default=None)
    c.add_argument("--tz", default=None)
    c.add_argument("--geocode", action="store_true", help="联网查地名（须经用户同意）")
    c.add_argument("--at", default=None, help="起念时刻 'YYYY-MM-DD HH:MM'（当地钟表时）；默认现在")
    c.add_argument("--case", default=None, help="事关命主时：命主的案例目录（并列其三盘此刻运限）")
    c.add_argument("--hyp", default=None, help="命主盘起盘假设（默认取对轨采信者）")
    c.add_argument("--dir", default=None, help="占事目录（默认 <case>/zhan 或 ./zhan）")
    c.set_defaults(func=cmd_cast)

    r = sub.add_parser("register", help="封存预测")
    r.add_argument("--dir", default=None)
    r.add_argument("--case", default=None)
    r.add_argument("--cast", required=True, help="现场盘编号，如 Z1")
    r.add_argument("--predict", required=True, help="具体、可检验的预测")
    r.add_argument("--check-by", dest="check_by", required=True, help="回访日 YYYY-MM-DD")
    r.set_defaults(func=cmd_register)

    s = sub.add_parser("resolve", help="回访记录结果")
    s.add_argument("--dir", default=None)
    s.add_argument("--case", default=None)
    s.add_argument("--entry", required=True, help="封存条目编号，如 Q1")
    s.add_argument("--outcome", required=True, choices=OUTCOMES)
    s.add_argument("--text", required=True, help="实际结果（用户原话）")
    s.set_defaults(func=cmd_resolve)

    t = sub.add_parser("stats", help="命中率汇总与逾期清单")
    t.add_argument("--dir", default=None)
    t.add_argument("--case", default=None)
    t.set_defaults(func=cmd_stats)

    a = ap.parse_args(argv)
    try:
        return a.func(a)
    except ChartError as e:
        die(str(e))
    except ValueError as e:
        die(str(e), doctor_hint=False)


if __name__ == "__main__":
    sys.exit(main())
