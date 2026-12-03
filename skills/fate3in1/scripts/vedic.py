# -*- coding: utf-8 -*-
# Part of Fate3in1. Copyright (C) 2026 Fate3in1 contributors.
# SPDX-License-Identifier: AGPL-3.0-only
"""吠陀（Parashari）：调用 vendored vedic-calculator 引擎（AGPL-3.0，CNWU16/vedic-astro-skills），
补充三级运查询、慢行星过运与换座日期。只出事实，不下断语。

引擎口径（上游决定，本模块不改）：恒星黄道 True Chitra 岁差、整宫制、Rahu 取平交点、
Vimshottari 三级运（MD/AD/PD）。
"""
from __future__ import annotations

import contextlib
import io
import sys
from datetime import date, datetime, timedelta, timezone

from common import VEDIC_DIR

if VEDIC_DIR not in sys.path:
    sys.path.insert(0, VEDIC_DIR)

PLANET_CN = {"Sun": "太阳", "Moon": "月亮", "Mars": "火星", "Mercury": "水星", "Jupiter": "木星",
             "Venus": "金星", "Saturn": "土星", "Rahu": "罗睺", "Ketu": "计都"}
SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
         "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
SIGN_CN = dict(zip(SIGNS, ["白羊", "金牛", "双子", "巨蟹", "狮子", "处女",
                           "天秤", "天蝎", "射手", "摩羯", "水瓶", "双鱼"]))
DIGNITY_CN = {"exalted": "入旺", "debilitated": "落陷", "own": "本座", "moolatrikona": "三方旺",
              "great_friend": "大友", "friend": "友", "neutral": "中", "enemy": "敌", "great_enemy": "大敌"}
ORDER = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"]

_ENGINE = None


def engine():
    """Lazy import; the engine/PyJHora print noise to stdout on import."""
    global _ENGINE
    if _ENGINE is None:
        with contextlib.redirect_stdout(io.StringIO()):
            import engine as e  # noqa: WPS433  (vendored module)
        _ENGINE = e
    return _ENGINE


def _jd(instant_utc: datetime) -> float:
    e = engine()
    u = instant_utc.astimezone(timezone.utc)
    return e.swe.julday(u.year, u.month, u.day, u.hour + u.minute / 60.0 + u.second / 3600.0)


def lagna_sign(instant_utc: datetime, lat: float, lon: float) -> str:
    return lagna_detail(instant_utc, lat, lon)[0]


def lagna_detail(instant_utc: datetime, lat: float, lon: float):
    """(上升星座, D9 上升星座)。"""
    e = engine()
    e._ensure_swe_state()
    lg = e.calc_lagna(_jd(instant_utc), lat, lon)
    nav = e.calc_navamsha(lg["longitude"])
    nav_sign = nav[0] if isinstance(nav, (list, tuple)) else (nav.get("sign") if isinstance(nav, dict) else nav)
    return lg["sign"], nav_sign


def full_chart(hyp, place, as_of: datetime):
    """完整本命盘（上游 calculate_full_chart 的原始 dict）。"""
    e = engine()
    lc = hyp.local_civil
    with contextlib.redirect_stdout(io.StringIO()):
        chart = e.calculate_full_chart(lc.year, lc.month, lc.day, lc.hour, lc.minute,
                                       place.lat, place.lon, tz_str=place.tz, second=lc.second,
                                       as_of=as_of, fold=hyp.local_fold)
    if chart.get("calc_errors"):
        # 附加项失败不致命，但必须显式告知
        chart.setdefault("_warnings", []).append("吠陀引擎部分附加项未算出：%s" % chart["calc_errors"])
    return chart


def structured_markdown(chart, hyp, place, gender_cn: str, precision: str) -> str:
    """上游 canonical structured_data.md（供深度吠陀分析与 dasha_query.py 使用）。"""
    with contextlib.redirect_stdout(io.StringIO()):
        from transit import calc_transit
        from formatter import format_structured_data
        tr = calc_transit(chart["lagna"]["sign_idx"], chart["planets"]["Moon"]["sign_idx"], place.tz)
        lc = hyp.local_civil
        meta = dict(dob=lc.strftime("%Y-%m-%d"), time=lc.strftime("%H:%M"), place=place.name,
                    lat=place.lat, lon=place.lon, time_precision=precision,
                    time_source="命主提供（Fate3in1 起盘假设 %s）" % hyp.id, effective_precision=precision)
        return format_structured_data(chart, tr, meta, dict(gender=gender_cn, relationship="[待填]"))


def summary(chart) -> dict:
    """渲染与合参用的紧凑摘要。"""
    lg = chart["lagna"]
    planets = []
    for name in ORDER:
        p = chart["planets"][name]
        dig = chart["dignity"].get(name, {})
        sb = chart.get("shadbala", {}).get(name, {})
        planets.append({
            "name": name, "cn": PLANET_CN[name], "sign": p["sign"], "sign_cn": SIGN_CN[p["sign"]],
            "deg": p["deg_str"], "house": p["house"], "retro": bool(p.get("retrograde")) and name not in ("Rahu", "Ketu"),
            "nakshatra": "%s-%s" % (p["nakshatra"]["name"], p["nakshatra"]["pada"]),
            "dignity": DIGNITY_CN.get(dig.get("compound") or dig.get("basic") or "", dig.get("compound") or ""),
            "d9": chart["d9"].get(name, ["", 0])[0], "vargottama": bool(chart["vargottama"].get(name)),
            "combust": name in chart.get("combustion", {}),
            "shadbala_pct": sb.get("strength_pct"),
            "lords": [int(h) for h, v in chart["house_lords"].items() if v["lord"] == name],
            "functional": chart.get("functional_nature", {}).get(name, {}).get("nature_cn", ""),
        })
    houses = []
    for h in range(1, 13):
        hl = chart["house_lords"][str(h)] if str(h) in chart["house_lords"] else chart["house_lords"][h]
        occupants = [PLANET_CN[n] for n in ORDER if chart["planets"][n]["house"] == h]
        sav = chart["sav_by_house"].get(str(h)) or chart["sav_by_house"].get(h)
        houses.append({"house": h, "sign": hl["sign"], "sign_cn": SIGN_CN[hl["sign"]], "domain": hl["domain"],
                       "lord": hl["lord"], "lord_cn": PLANET_CN[hl["lord"]], "lord_house": hl["lord_house"],
                       "occupants": occupants, "sav": sav["value"] if sav else None})
    kar = {k: p for k, p, _deg in chart["karakas"]["7k"]}
    yogas = []
    for group, val in (chart.get("yoga_prescan") or {}).items():
        if isinstance(val, dict) and "active" in val:
            if val.get("active"):
                yogas.append(group)
        elif isinstance(val, dict):
            yogas += ["%s.%s" % (group, k) for k, v in val.items() if isinstance(v, dict) and v.get("active")]
    return {
        "lagna": {"sign": lg["sign"], "sign_cn": SIGN_CN[lg["sign"]], "deg": lg["deg_str"],
                  "nakshatra": "%s-%s" % (lg["nakshatra"]["name"], lg["nakshatra"]["pada"])},
        "d9_lagna": chart["d9"]["Lagna"][0],
        "moon_sign": chart["planets"]["Moon"]["sign"],
        "planets": planets, "houses": houses,
        "karakas": {"AK": kar.get("AK"), "AmK": kar.get("AmK"), "DK": chart["karakas"].get("dk_7k")},
        "special_points": chart.get("special_points", {}),
        "yogas_active": yogas,
        "engine": chart.get("calc_meta", {}),
        "warnings": chart.get("_warnings", []),
    }


# ───────────────────────────── 三级运 ─────────────────────────────

def _d(s: str) -> date:
    return date.fromisoformat(s[:10]) if len(s) >= 10 else date.fromisoformat(s + "-01")


def dasha_at(chart, d: date) -> dict:
    """某日所在的 MD / AD / PD。"""
    for md in chart["dashas"]:
        for ad in md["antardashas"]:
            if _d(ad["start"]) <= d < _d(ad["end"]):
                pd = next((p for p in ad.get("pratyantardashas", []) if _d(p["start"]) <= d < _d(p["end"])), None)
                return {"md": md["planet"], "md_span": (md["start"], md["end"]),
                        "ad": ad["planet"], "ad_span": (ad["start"], ad["end"]),
                        "pd": pd["planet"] if pd else "", "pd_span": (pd["start"], pd["end"]) if pd else ("", "")}
    return {}


def periods_between(chart, d0: date, d1: date, level: str = "ad") -> list:
    """[d0, d1) 内重叠的 AD 或 PD 段。"""
    out = []
    for md in chart["dashas"]:
        for ad in md["antardashas"]:
            if level == "ad":
                if _d(ad["start"]) < d1 and _d(ad["end"]) > d0:
                    out.append({"md": md["planet"], "ad": ad["planet"], "start": ad["start"], "end": ad["end"]})
                continue
            for p in ad.get("pratyantardashas", []):
                if _d(p["start"]) < d1 and _d(p["end"]) > d0:
                    out.append({"md": md["planet"], "ad": ad["planet"], "pd": p["planet"],
                                "start": p["start"], "end": p["end"]})
    return out


def lord_info(chart, planet: str) -> str:
    """行星：落宫 + 主管宫，如「木星(落12宫·主6/9宫)」。"""
    p = chart["planets"][planet]
    lords = [h for h, v in chart["house_lords"].items() if v["lord"] == planet]
    lords = sorted(int(h) for h in lords)
    s = "%s(落%d宫" % (PLANET_CN[planet], p["house"])
    if lords:
        s += "·主%s宫" % "/".join(str(h) for h in lords)
    return s + ")"


# ───────────────────────────── 过运 ─────────────────────────────

TRANSIT_PLANETS = ("Sun", "Mars", "Jupiter", "Saturn", "Rahu")


def _sid_lon(jd: float, name: str):
    e = engine()
    e._ensure_swe_state()
    pid = e.swe.MEAN_NODE if name == "Rahu" else e.PLANETS_SWE[name]
    res = e.swe.calc_ut(jd, pid, e.PLANET_FLAGS)[0]
    return res[0] % 360.0, res[3]


def transit_at(chart, d: date, planets=TRANSIT_PLANETS) -> dict:
    lag = chart["lagna"]["sign_idx"]
    moon = chart["planets"]["Moon"]["sign_idx"]
    jd = _jd(datetime(d.year, d.month, d.day, 6, 0, tzinfo=timezone.utc))
    row = {}
    for n in planets:
        lon, speed = _sid_lon(jd, n)
        si = int(lon // 30)
        row[n] = {"sign": SIGNS[si], "h_lagna": (si - lag) % 12 + 1, "h_moon": (si - moon) % 12 + 1,
                  "retro": speed < 0 and n != "Rahu"}
        if n == "Rahu":
            ki = (si + 6) % 12
            row["Ketu"] = {"sign": SIGNS[ki], "h_lagna": (ki - lag) % 12 + 1, "h_moon": (ki - moon) % 12 + 1,
                           "retro": False}
    sat = SIGNS.index(row["Saturn"]["sign"]) if "Saturn" in row else None
    if sat is not None:
        rel = (sat - moon) % 12
        row["sade_sati"] = {11: "第一阶段(月前一座)", 0: "第二阶段(月亮本座)", 1: "第三阶段(月后一座)"}.get(rel, "")
        row["ashtama_shani"] = rel == 7   # 土星过月亮起第 8 座
        row["kantaka_shani"] = rel in (3, 6, 9)
    return row


def ingresses(chart, d0: date, d1: date, planets=("Jupiter", "Saturn", "Rahu")) -> list:
    """[d0, d1) 内慢行星换座（含逆行退回）日期，逐日扫描。"""
    lag = chart["lagna"]["sign_idx"]
    out = []
    prev = {}
    d = d0 - timedelta(days=1)
    while d < d1:
        jd = _jd(datetime(d.year, d.month, d.day, 0, 0, tzinfo=timezone.utc))
        for n in planets:
            si = int(_sid_lon(jd, n)[0] // 30)
            if n in prev and prev[n] != si and d >= d0:
                out.append({"planet": n, "date": d.isoformat(), "from": SIGNS[prev[n]], "to": SIGNS[si],
                            "h_lagna": (si - lag) % 12 + 1})
            prev[n] = si
        d += timedelta(days=1)
    return out
