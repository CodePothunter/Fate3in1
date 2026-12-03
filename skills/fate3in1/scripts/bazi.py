# -*- coding: utf-8 -*-
# Part of Fate3in1. Copyright (C) 2026 Fate3in1 contributors.
# SPDX-License-Identifier: AGPL-3.0-only
"""八字：四柱、十神、藏干、旺衰要素、神煞、大运、流年、流月——只出事实，不下断语。

历法计算由 lunar_python（MIT，6tail）完成；本模块只做取数与关系标注。
口径：
  - 年/月柱 = 节气（UTC+8 瞬间），日/时柱 = 真太阳时（默认）
  - 晚子时默认日柱换次日（sect=1），可切换
  - 大运按分钟精度起运（getYun sect=2）
  - 流年以立春为界；流月以「节」为界（寅月始于立春）
"""
from __future__ import annotations

from datetime import date, datetime

from lunar_python import Solar

from shensha import compute_shensha

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"
GAN5X = dict(zip(GAN, "木木火火土土金金水水"))
ZHI5X = dict(zip(ZHI, "水土木木土火火土金金土水"))
HIDDEN = {
    "子": ["癸"], "丑": ["己", "癸", "辛"], "寅": ["甲", "丙", "戊"], "卯": ["乙"],
    "辰": ["戊", "乙", "癸"], "巳": ["丙", "庚", "戊"], "午": ["丁", "己"], "未": ["己", "丁", "乙"],
    "申": ["庚", "壬", "戊"], "酉": ["辛"], "戌": ["戊", "辛", "丁"], "亥": ["壬", "甲"],
}
SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
SS_GROUP = {"比肩": "比劫", "劫财": "比劫", "食神": "食伤", "伤官": "食伤", "正财": "财", "偏财": "财",
            "正官": "官杀", "七杀": "官杀", "正印": "印", "偏印": "印"}
GROUPS = ("比劫", "食伤", "财", "官杀", "印")
PILLARS = ("年", "月", "日", "时")
PILLAR_ROLE = {"年": "祖上·早年·外部环境", "月": "父母兄弟·成长环境·事业平台(月令)",
               "日": "命主自身(日干)·配偶宫(日支)", "时": "子女·晚年·下属与成果"}

JIE_NAMES = ("立春", "惊蛰", "清明", "立夏", "芒种", "小暑", "立秋", "白露", "寒露", "立冬", "大雪", "小寒")

_pairs = lambda s: {frozenset(p) for p in s}
CHONG = _pairs(("子午", "丑未", "寅申", "卯酉", "辰戌", "巳亥"))
HE6 = _pairs(("子丑", "寅亥", "卯戌", "辰酉", "巳申", "午未"))
HAI = _pairs(("子未", "丑午", "寅巳", "卯辰", "申亥", "酉戌"))
PO = _pairs(("子酉", "丑辰", "寅亥", "卯午", "巳申", "未戌"))
GAN_HE = _pairs(("甲己", "乙庚", "丙辛", "丁壬", "戊癸"))
GAN_CHONG = _pairs(("甲庚", "乙辛", "丙壬", "丁癸"))
SANHE = {"申子辰": "水", "寅午戌": "火", "巳酉丑": "金", "亥卯未": "木"}
SANHUI = {"寅卯辰": "木", "巳午未": "火", "申酉戌": "金", "亥子丑": "水"}


def shishen(day_gan: str, other_gan: str) -> str:
    dw, ow = GAN5X[day_gan], GAN5X[other_gan]
    same = GAN.index(day_gan) % 2 == GAN.index(other_gan) % 2
    if dw == ow:
        return "比肩" if same else "劫财"
    if SHENG[dw] == ow:
        return "食神" if same else "伤官"
    if SHENG[ow] == dw:
        return "偏印" if same else "正印"
    if KE[dw] == ow:
        return "偏财" if same else "正财"
    return "七杀" if same else "正官"


def shishen_zhi(day_gan: str, zhi: str) -> str:
    """地支十神取本气。"""
    return shishen(day_gan, HIDDEN[zhi][0])


def element_group(day_gan: str) -> dict:
    """五行 → 相对日主的十神组。"""
    dw = GAN5X[day_gan]
    out = {}
    for w in "木火土金水":
        if w == dw:
            out[w] = "比劫"
        elif SHENG[dw] == w:
            out[w] = "食伤"
        elif KE[dw] == w:
            out[w] = "财"
        elif KE[w] == dw:
            out[w] = "官杀"
        else:
            out[w] = "印"
    return out


def season_state(day_gan: str, month_zhi: str) -> str:
    """日主于月令的旺相休囚死：当令者旺，令生者相，生令者休，克令者囚，令克者死。"""
    dw, sw = GAN5X[day_gan], ZHI5X[month_zhi]
    if dw == sw:
        return "旺"
    if SHENG[sw] == dw:
        return "相"
    if SHENG[dw] == sw:
        return "休"
    if KE[dw] == sw:
        return "囚"
    return "死"


CHANGSHENG12 = ("长生", "沐浴", "冠带", "临官", "帝旺", "衰", "病", "死", "墓", "绝", "胎", "养")
_CS_START = {"甲": "亥", "丙": "寅", "戊": "寅", "庚": "巳", "壬": "申",
             "乙": "午", "丁": "酉", "己": "酉", "辛": "子", "癸": "卯"}


def dishi(day_gan: str, zhi: str) -> str:
    """日主在某地支的十二长生（星运）。阳干顺行、阴干逆行。"""
    start = ZHI.index(_CS_START[day_gan])
    step = (ZHI.index(zhi) - start) % 12 if GAN.index(day_gan) % 2 == 0 else (start - ZHI.index(zhi)) % 12
    return CHANGSHENG12[step]


def taiyuan(month_gz: str) -> str:
    """胎元：月干进一、月支进三。"""
    return GAN[(GAN.index(month_gz[0]) + 1) % 10] + ZHI[(ZHI.index(month_gz[1]) + 3) % 12]


def minggong(year_gan: str, month_zhi: str, hour_zhi: str) -> str:
    """命宫（与 lunar_python EightChar.getMingGong 同算法，但输入取最终四柱）：
    月支、时支都按 寅=1…丑=12 编号，和数 <14 以 14 减、否则以 26 减，得数从寅起；
    宫干 = (年干序+1)×2 + 得数（1=甲…10=癸 循环）。"""
    order = "寅卯辰巳午未申酉戌亥子丑"
    s = order.index(month_zhi) + 1 + order.index(hour_zhi) + 1
    off = 26 - s if s >= 14 else 14 - s
    g = (GAN.index(year_gan) + 1) * 2 + off
    while g > 10:
        g -= 10
    return GAN[g - 1] + order[off - 1]


def zhi_relations(z: str, pillars, labels=PILLARS) -> list:
    """某地支（流年/大运/流月）对四柱地支的冲合害破、伏吟；加入后成三合/三会/三刑才标。"""
    bits = []
    for lab, (_g, pz) in zip(labels, pillars):
        if pz == z:
            bits.append("伏吟%s支" % lab)
            continue
        pr = frozenset((z, pz))
        for rel, name in ((CHONG, "冲"), (HE6, "合"), (HAI, "害"), (PO, "破")):
            if pr in rel:
                bits.append("%s%s支%s" % (name, lab, pz))
    zs = {pz for _g, pz in pillars} | {z}
    for combo, wx in list(SANHE.items()) + list(SANHUI.items()):
        if z in combo and set(combo) <= zs:
            bits.append("%s%s局(%s)" % (combo, "三合" if combo in SANHE else "三会", wx))
    if z in "寅巳申" and set("寅巳申") <= zs:
        bits.append("寅巳申三刑")
    if z in "丑戌未" and set("丑戌未") <= zs:
        bits.append("丑戌未三刑")
    if z in "子卯" and set("子卯") <= zs:
        bits.append("子卯刑")
    if z in "辰午酉亥" and [pz for _g, pz in pillars].count(z) >= 1:
        bits.append("%s%s自刑" % (z, z))
    return bits


def gan_relations(g: str, pillars, labels=PILLARS) -> list:
    bits = []
    for lab, (pg, _z) in zip(labels, pillars):
        pr = frozenset((g, pg))
        if pr in GAN_HE:
            bits.append("合%s干%s" % (lab, pg))
        elif pr in GAN_CHONG:
            bits.append("冲%s干%s" % (lab, pg))
    return bits


def pair_relation(a: str, b: str) -> str:
    """两组干支之间（如流年 vs 大运）的干、支关系。"""
    bits = []
    if a[0] == b[0]:
        bits.append("干比和")
    elif frozenset((a[0], b[0])) in GAN_HE:
        bits.append("干合")
    elif frozenset((a[0], b[0])) in GAN_CHONG:
        bits.append("干冲")
    if a[1] == b[1]:
        bits.append("支伏吟")
    else:
        for rel, name in ((CHONG, "支冲"), (HE6, "支合"), (HAI, "支害"), (PO, "支破")):
            if frozenset((a[1], b[1])) in rel:
                bits.append(name)
    return "、".join(bits) or "—"


def _ec(dt: datetime, sect: int):
    ec = Solar.fromYmdHms(dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second).getLunar().getEightChar()
    ec.setSect(sect)
    return ec


def natal(bj_time: datetime, zhi_time: datetime, gender: str, zi_rule: str = "late_zi_next_day") -> dict:
    """本命八字。bj_time 定年/月柱与大运；zhi_time 定日/时柱。"""
    sect = 1 if zi_rule == "late_zi_next_day" else 2
    ec_bj = _ec(bj_time, sect)
    ec_tz = _ec(zhi_time, sect)
    pillars = [(ec_bj.getYearGan(), ec_bj.getYearZhi()), (ec_bj.getMonthGan(), ec_bj.getMonthZhi()),
               (ec_tz.getDayGan(), ec_tz.getDayZhi()), (ec_tz.getTimeGan(), ec_tz.getTimeZhi())]
    warnings = []
    lun = Solar.fromYmdHms(bj_time.year, bj_time.month, bj_time.day,
                           bj_time.hour, bj_time.minute, bj_time.second).getLunar()
    for jie, side in ((lun.getPrevJie(), "后"), (lun.getNextJie(), "前")):
        js = jie.getSolar()
        gap_h = abs((datetime(js.getYear(), js.getMonth(), js.getDay(), js.getHour(), js.getMinute(),
                              js.getSecond()) - bj_time).total_seconds()) / 3600.0
        if gap_h < 24:
            warnings.append("出生在%s（%s）%s %.1f 小时内：月柱%s对出生时刻精度敏感" % (
                jie.getName(), js.toYmdHms(), side, gap_h, "（及年柱）" if jie.getName() == "立春" else ""))
    dg = pillars[2][0]
    sx = compute_shensha([p[0] for p in pillars], [p[1] for p in pillars])

    rows = []
    for i, (lab, (g, z)) in enumerate(zip(PILLARS, pillars)):
        rows.append({
            "pillar": lab, "role": PILLAR_ROLE[lab], "ganzhi": g + z,
            "gan_ss": "日主" if i == 2 else shishen(dg, g),
            "zhi_ss": shishen_zhi(dg, z),
            "hidden": [{"gan": h, "ss": shishen(dg, h), "wx": GAN5X[h]} for h in HIDDEN[z]],
            "shensha": sx["per_pillar"][i],
        })
    # 五行粗算：天干 1；地支本/中/余气 2/1.5/1。只作参考，不作旺衰判决。
    score = {w: 0.0 for w in "木火土金水"}
    for g, z in pillars:
        score[GAN5X[g]] += 1.0
        for k, h in enumerate(HIDDEN[z]):
            score[GAN5X[h]] += (2.0, 1.5, 1.0)[k]
    grp = element_group(dg)
    gan_cnt = {k: 0 for k in GROUPS}
    zhi_cnt = {k: 0 for k in GROUPS}
    for i, (g, z) in enumerate(pillars):
        if i != 2:
            gan_cnt[SS_GROUP[shishen(dg, g)]] += 1
        for h in HIDDEN[z]:
            zhi_cnt[SS_GROUP[shishen(dg, h)]] += 1
    roots = ["%s支%s藏%s" % (PILLARS[i], z, h) for i, (_g, z) in enumerate(pillars)
             for h in HIDDEN[z] if GAN5X[h] == GAN5X[dg]]
    support_stems = [PILLARS[i] + "干" + g for i, (g, _z) in enumerate(pillars)
                     if i != 2 and SS_GROUP[shishen(dg, g)] in ("比劫", "印")]
    strength = {
        "得令": "日主%s于月令%s为「%s」" % (dg, pillars[1][1], season_state(dg, pillars[1][1])),
        "得地(通根)": roots or ["无"],
        "得势(天干比印)": support_stems or ["无"],
    }
    gender_int = 1 if gender == "M" else 0
    yun = ec_bj.getYun(gender_int, 2)
    dayun = []
    ss = yun.getStartSolar()
    for i, dy in enumerate(yun.getDaYun(11)):
        gz = dy.getGanZhi()
        # 交运日：起运日 + 10×(i-1) 年（i=0 为童限，从出生起）
        start_date = ("%04d-%02d-%02d" % (ss.getYear() + 10 * (i - 1), ss.getMonth(), ss.getDay())) if i else ""
        dayun.append({
            "ganzhi": gz or "", "start_date": start_date,
            "start_year": dy.getStartYear(), "end_year": dy.getEndYear(),
            "start_age": dy.getStartAge(), "end_age": dy.getEndAge(),
            "gan_ss": shishen(dg, gz[0]) if gz else "", "zhi_ss": shishen_zhi(dg, gz[1]) if gz else "",
            "natal_rel": (gan_relations(gz[0], pillars) + zhi_relations(gz[1], pillars)) if gz else [],
        })
    return {
        "pillars": rows,
        "bazi": " ".join(g + z for g, z in pillars),
        "day_master": dg, "day_master_wx": GAN5X[dg],
        "nayin": [ec_bj.getYearNaYin(), ec_bj.getMonthNaYin(), ec_tz.getDayNaYin(), ec_tz.getTimeNaYin()],
        # 星运、胎元、命宫一律由最终四柱计算——不能用 ec_bj/ec_tz 的内置方法：
        # 二者的日干或月柱可能不是最终采用的那一个（非 UTC+8 出生地、午夜附近）。
        "dishi": [dishi(dg, z) for _g, z in pillars],
        "wuxing_score": score, "wuxing_group": grp,
        "gan_count": gan_cnt, "hidden_count": zhi_cnt,
        "strength_facts": strength,
        "kongwang": sx["空亡"], "taiyuan": taiyuan(pillars[1][0] + pillars[1][1]),
        "minggong": minggong(pillars[0][0], pillars[1][1], pillars[3][1]),
        "yun_start": "出生后约%d年%d月%d天起运（%s，%s排）" % (
            yun.getStartYear(), yun.getStartMonth(), yun.getStartDay(),
            yun.getStartSolar().toYmd(), "顺" if yun.isForward() else "逆"),
        "dayun": dayun,
        "warnings": warnings,
        "_pillars_raw": pillars,
    }


def dayun_at(nat: dict, year: int):
    for d in nat["dayun"]:
        if d["start_year"] <= year <= d["end_year"]:
            return d
    return None


def liunian(nat: dict, year: int) -> dict:
    """公历年 year 对应的流年（立春起）。"""
    pillars, dg = nat["_pillars_raw"], nat["day_master"]
    lun = Solar.fromYmd(year, 6, 1).getLunar()
    gz = lun.getYearInGanZhiExact()
    lichun = Solar.fromYmd(year, 2, 15).getLunar().getPrevJie().getSolar().toYmd()
    dy = dayun_at(nat, year)
    switch = next((d for d in nat["dayun"] if d["start_date"].startswith("%04d-" % year)), None)
    return {
        "year": year, "ganzhi": gz, "from": lichun,
        "gan_ss": shishen(dg, gz[0]), "zhi_ss": shishen_zhi(dg, gz[1]),
        "natal_rel": gan_relations(gz[0], pillars) + zhi_relations(gz[1], pillars),
        "dayun_switch": ("%s 交 %s 大运" % (switch["start_date"], switch["ganzhi"])) if switch else "",
        "dayun": dy["ganzhi"] if dy else "",
        "vs_dayun": pair_relation(gz, dy["ganzhi"]) if dy and dy["ganzhi"] else "—",
    }


def liuyue(nat: dict, year: int) -> list:
    """流年 year 的 12 个节气月（寅月…丑月），含起止公历日。"""
    pillars, dg = nat["_pillars_raw"], nat["day_master"]
    probes = [(year, m, 15) for m in range(2, 13)] + [(year + 1, 1, 15)]
    starts = []
    for (yy, mm, dd) in probes:
        jie = Solar.fromYmd(yy, mm, dd).getLunar().getPrevJie()
        starts.append((jie.getName(), jie.getSolar()))
    year_gz = Solar.fromYmd(year, 6, 1).getLunar().getYearInGanZhiExact()
    out = []
    for i, (name, sol) in enumerate(starts):
        d0 = date(sol.getYear(), sol.getMonth(), sol.getDay())
        if i + 1 < len(starts):
            n = starts[i + 1][1]
            d1 = date(n.getYear(), n.getMonth(), n.getDay())
        else:
            n = Solar.fromYmd(year + 1, 2, 15).getLunar().getPrevJie().getSolar()
            d1 = date(n.getYear(), n.getMonth(), n.getDay())
        gz = Solar.fromYmd(probes[i][0], probes[i][1], probes[i][2]).getLunar().getMonthInGanZhiExact()
        out.append({
            "jie": name, "from": d0.isoformat(), "to": d1.isoformat(), "ganzhi": gz,
            "gan_ss": shishen(dg, gz[0]), "zhi_ss": shishen_zhi(dg, gz[1]),
            "natal_rel": gan_relations(gz[0], pillars) + zhi_relations(gz[1], pillars),
            "vs_liunian": pair_relation(gz, year_gz),
        })
    return out
