# -*- coding: utf-8 -*-
# Part of Fate3in1. Copyright (C) 2026 Fate3in1 contributors.
# SPDX-License-Identifier: AGPL-3.0-only
"""Markdown 渲染：本命三盘 / 逐年时间线 / 流月。只排事实，不打分、不下断语。"""
from __future__ import annotations

from datetime import date

import vedic as V

PALACE_ORDER = ["命宫", "兄弟宫", "夫妻宫", "子女宫", "财帛宫", "疾厄宫",
                "迁移宫", "仆役宫", "官禄宫", "田宅宫", "福德宫", "父母宫"]
KEY_FLOW = ("禄", "羊", "陀", "马", "魁", "钺", "昌", "曲", "鸾", "喜")


def _j(xs, sep="、", empty="—"):
    xs = [x for x in xs if x]
    return sep.join(xs) if xs else empty


def _star(s):
    t = s["name"]
    if s.get("brightness"):
        t += "[%s]" % s["brightness"]
    if s.get("birthMutagen"):
        t += "[生年%s]" % s["birthMutagen"]
    if s.get("selfOut"):
        t += "[↓%s]" % s["selfOut"]
    if s.get("selfIn"):
        t += "[↑%s]" % s["selfIn"]
    return t


def _mut(ms):
    return " ".join("%s·%s→%s" % (m["mutagen"], m["star"], m["palace"]) for m in ms)


def ziwei_palace_table(zw, decadal=True):
    """紫微十二宫事实表（本命盘与紫占现场盘共用）。现场盘不看大限，decadal=False 省去该列。"""
    head = ["宫位", "干支", "主星", "辅星", "杂曜"] + (["大限(虚岁)"] if decadal else []) + ["宫干飞化", "三方四正"]
    o = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    by_name = {p["name"]: p for p in zw["palaces"]}
    for name in PALACE_ORDER:
        p = by_name.get(name)
        if not p:
            continue
        tag = name + ("·身" if p["isBody"] else "") + ("·来因" if p["isOrigin"] else "")
        cells = [tag, p["stem"] + p["branch"], _j([_star(s) for s in p["major"]], "，", "空宫"),
                 _j([_star(s) for s in p["minor"]], "，"), _j(p["adjective"], "，")]
        if decadal:
            cells.append("%s–%s" % (p["decadal"]["range"][0], p["decadal"]["range"][1]))
        cells += [_mut(p["fly"]), _j(p["surround"], "/")]
        o.append("| " + " | ".join(cells) + " |")
    return o


TAIJI_ROWS = [("夫妻宫", "配偶"), ("父母宫", "父母（飞星派：父）"), ("兄弟宫", "兄弟姐妹（飞星派：母）"),
              ("子女宫", "子女"), ("仆役宫", "朋友·合伙·客户")]


def taiji(zw, pivot):
    """立太极：以本命 pivot 宫为某六亲的命宫，返回 {该六亲的宫名: 本命宫名}。宫序逆行：兄弟 = 命 index − 1。"""
    by_idx = {p["index"]: p["name"] for p in zw["palaces"]}
    t = next(p["index"] for p in zw["palaces"] if p["name"] == pivot)
    return {name: by_idx[(t - k) % 12] for k, name in enumerate(PALACE_ORDER)}


def ziwei_taiji_table(zw):
    """六亲转宫（立太极）事实表：某六亲的某宫落在本命哪一宫。配合各宫宫干飞化与逐年叠宫使用。"""
    short = [n.replace("宫", "") for n in PALACE_ORDER]
    o = ["**六亲转宫（立太极）**：以该六亲宫为其命宫，其余各宫依次落在本命何宫（如「配偶的疾厄」=本命仆役宫）。",
         "", "| 太极点（六亲） | " + " | ".join("其" + s for s in short) + " |",
         "|" + "---|" * (len(short) + 1)]
    for pivot, who in TAIJI_ROWS:
        m = taiji(zw, pivot)
        o.append("| %s · %s | %s |" % (pivot, who, " | ".join(m[n].replace("宫", "") for n in PALACE_ORDER)))
    return o


# ───────────────────────────── 本命 ─────────────────────────────

def natal_md(label, b, hyp, nat, zw, vsum, as_of, vedic_now, structured_name):
    o = []
    g_cn = "男" if b.gender == "M" else "女"
    o.append("# 三盘本命 · %s · 起盘假设 %s" % (label, hyp.id))
    o.append("")
    o.append("## 〇、起盘信息与可信度")
    o.append("")
    o.append("- 性别：%s；出生地：%s（%.4f, %.4f；时区 %s；来源 %s）" % (
        g_cn, b.place.name, b.place.lat, b.place.lon, b.place.tz, b.place.source))
    o.append("- 当地钟表时：%s；UTC：%s；北京时间：%s" % (
        hyp.local_civil.strftime("%Y-%m-%d %H:%M"), hyp.instant_utc.strftime("%Y-%m-%d %H:%M"),
        hyp.bj_time.strftime("%Y-%m-%d %H:%M")))
    o.append("- 时辰口径：%s → **%s时**（%s）；钟点窗口 %s–%s 内本假设成立" % (
        "真太阳时" if hyp.zhi_basis == "tst" else "钟表时", hyp.zhi, hyp.zhi_time.strftime("%Y-%m-%d %H:%M"),
        hyp.window[0], hyp.window[1]))
    o.append("- 吠陀上升：**%s(%s) %s**，D9 上升 %s" % (
        vsum["lagna"]["sign"], vsum["lagna"]["sign_cn"], vsum["lagna"]["deg"], vsum["d9_lagna"]))
    for n in hyp.notes:
        o.append("- 注：%s" % n)
    for w in nat["warnings"] + vsum["warnings"]:
        o.append("- ⚠️ %s" % w)
    zw_year = zw["meta"]["chineseDate"].split(" ")[0]
    bz_year = nat["pillars"][0]["ganzhi"]
    if zw_year != bz_year:
        o.append("- ⚠️ 紫微年干支 %s（正月初一为界）≠ 八字年柱 %s（立春为界）：两系统年界本就不同，"
                 "紫微生年四化按 %s 干。" % (zw_year, bz_year, zw_year))
    o.append("- 排盘基准日（判断“当前”运限）：%s" % as_of.isoformat())
    o.append("")

    # 八字
    o.append("## 一、八字（子平）")
    o.append("")
    o.append("| 柱 | 职能 | 干支 | 天干十神 | 地支本气 | 藏干(十神) | 纳音 | 星运 | 神煞 |")
    o.append("|---|---|---|---|---|---|---|---|---|")
    for i, r in enumerate(nat["pillars"]):
        o.append("| %s柱 | %s | **%s** | %s | %s | %s | %s | %s | %s |" % (
            r["pillar"], r["role"], r["ganzhi"], r["gan_ss"], r["zhi_ss"],
            " ".join("%s(%s)" % (h["gan"], h["ss"]) for h in r["hidden"]),
            nat["nayin"][i], nat["dishi"][i], _j(r["shensha"])))
    o.append("")
    o.append("- 日主：**%s%s**；旺衰要素（事实，不代判身强弱）：%s；得地 %s；得势 %s" % (
        nat["day_master"], nat["day_master_wx"], nat["strength_facts"]["得令"],
        _j(nat["strength_facts"]["得地(通根)"]), _j(nat["strength_facts"]["得势(天干比印)"])))
    ws = nat["wuxing_score"]
    o.append("- 五行粗算（天干1，地支本/中/余气 2/1.5/1）：%s" % " ".join(
        "%s%s(%s)" % (w, ("%g" % ws[w]) if ws[w] else "无", nat["wuxing_group"][w]) for w in "木火土金水"))
    o.append("- 十神透干：%s；藏干：%s" % (
        " ".join("%s%s" % (k, v or "无") for k, v in nat["gan_count"].items()),
        " ".join("%s%s" % (k, v or "无") for k, v in nat["hidden_count"].items())))
    o.append("- 空亡：%s；胎元 %s；命宫 %s" % ("".join(nat["kongwang"]), nat["taiyuan"], nat["minggong"]))
    o.append("- 起运：%s" % nat["yun_start"])
    o.append("")
    o.append("| 大运 | 交运日 | 公历年 | 虚岁 | 天干十神 | 地支十神 | 对原局 |")
    o.append("|---|---|---|---|---|---|---|")
    for d in nat["dayun"]:
        o.append("| %s | %s | %d–%d | %d–%d | %s | %s | %s |" % (
            d["ganzhi"] or "童限", d["start_date"] or "出生", d["start_year"], d["end_year"], d["start_age"], d["end_age"],
            d["gan_ss"] or "—", d["zhi_ss"] or "—", _j(d["natal_rel"])))
    o.append("")

    # 紫微
    m = zw["meta"]
    o.append("## 二、紫微斗数（iztro %s）" % zw["engine"]["version"])
    o.append("")
    o.append("- 农历：%s %s（%s）；四柱(非节气)：%s" % (m["lunarDate"], m["time"], m["timeRange"], m["chineseDate"]))
    o.append("- 五行局：%s；命主 %s；身主 %s；命宫在%s，身宫在%s" % (
        m["fiveElementsClass"], m["soul"], m["body"], m["soulBranch"], m["bodyBranch"]))
    o.append("- 生年四化：%s" % _mut(m["birthMutagen"]))
    o.append("- 符号：[庙旺得利平不陷]亮度；[生年X]生年四化；[↓X]离心自化（本宫干化本宫星）；[↑X]向心自化（对宫干化入）")
    o.append("")
    o += ziwei_palace_table(zw)
    o.append("")
    o += ziwei_taiji_table(zw)
    o.append("")

    # 吠陀
    o.append("## 三、吠陀占星（Parashari；engine %s，%s 岁差）" % (
        vsum["engine"].get("engine_version", "?"), "True Chitra"))
    o.append("")
    o.append("- 上升 %s(%s) %s，星宿 %s；D9 上升 %s；月亮 %s" % (
        vsum["lagna"]["sign"], vsum["lagna"]["sign_cn"], vsum["lagna"]["deg"], vsum["lagna"]["nakshatra"],
        vsum["d9_lagna"], vsum["moon_sign"]))
    k = vsum["karakas"]
    o.append("- 主要 Chara Karaka：AK(灵魂)=%s，AmK(事业)=%s，DK(配偶)=%s" % (
        V.PLANET_CN.get(k["AK"], k["AK"]), V.PLANET_CN.get(k["AmK"], k["AmK"]), V.PLANET_CN.get(k["DK"], k["DK"])))
    sp = vsum.get("special_points") or {}
    if sp:
        o.append("- 特殊点：%s" % "；".join("%s 在 %s(%s宫)" % (kk, vv.get("sign"), vv.get("house")) for kk, vv in sp.items()))
    o.append("")
    o.append("| 行星 | 星座 | 度 | 宫 | 星宿-足 | 尊贵 | D9 | 主管宫 | 功能 | 六力% | 标注 |")
    o.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for p in vsum["planets"]:
        flags = [x for x, on in (("逆", p["retro"]), ("燃", p["combust"]), ("V", p["vargottama"])) if on]
        o.append("| %s | %s | %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (
            p["cn"], p["sign_cn"], p["deg"], p["house"], p["nakshatra"], p["dignity"] or "—", p["d9"],
            _j([str(h) for h in sorted(p["lords"])], "/"), p["functional"] or "—",
            p["shadbala_pct"] if p["shadbala_pct"] is not None else "—", _j(flags, "")))
    o.append("")
    o.append("| 宫 | 星座 | 领域 | 宫主→落宫 | 宫内行星 | SAV |")
    o.append("|---|---|---|---|---|---|")
    for h in vsum["houses"]:
        o.append("| %d | %s | %s | %s→%d宫 | %s | %s |" % (
            h["house"], h["sign_cn"], h["domain"], h["lord_cn"], h["lord_house"], _j(h["occupants"]), h["sav"]))
    o.append("")
    if vedic_now:
        o.append("- 当前三级运（%s）：MD %s（%s→%s）/ AD %s（%s→%s）/ PD %s（%s→%s）" % (
            as_of.isoformat(), V.PLANET_CN[vedic_now["md"]], *vedic_now["md_span"],
            V.PLANET_CN[vedic_now["ad"]], *vedic_now["ad_span"],
            V.PLANET_CN.get(vedic_now["pd"], "—"), *vedic_now["pd_span"]))
    if vsum["yogas_active"]:
        o.append("- 引擎预扫到的格局（需人工复核成立条件）：%s" % "、".join(vsum["yogas_active"]))
    o.append("- 完整吠陀数据（分盘、六力细项、SAV/BAV、729 行三级运）：`%s`；"
             "按日期查询三级运：`python <SKILL>/vendor/vedic-calculator/scripts/dasha_query.py --file <案例目录>/%s --month YYYY-MM`"
             % (structured_name, structured_name))
    o.append("")
    return "\n".join(o)


# ───────────────────────────── 逐年 ─────────────────────────────

def _flow_key(flow):
    bits = []
    for pal, names in flow.items():
        ks = [n for n in names if any(n.endswith(k) for k in KEY_FLOW)]
        if ks:
            bits.append("%s:%s" % (pal, ",".join(ks)))
    return "；".join(bits)


FLOW_ORDER = ["命宫", "兄弟宫", "夫妻宫", "子女宫", "财帛宫", "疾厄宫",
              "迁移宫", "仆役宫", "官禄宫", "田宅宫", "福德宫", "父母宫"]


def _overlay(yz, dz):
    """叠宫：流年各宫 → 本命宫（· 同一位置的大限宫）。只列事实，不解读。"""
    yo, do = yz.get("overlay") or [], dz.get("overlay") or []
    if not yo:
        return ""
    dec_at = {d["index"]: d["flow"] for d in do}
    by_flow = {e["flow"]: e for e in yo}
    bits = []
    for f in FLOW_ORDER:
        e = by_flow.get(f)
        if not e:
            continue
        d = dec_at.get(e["index"])
        bits.append("流%s=本命%s%s" % (f.rstrip("宫") if f != "命宫" else "命", e["natal"],
                                      ("/大限" + d) if d else ""))
    return "；".join(bits)


def timeline_md(label, hyp, nat, zw, chart, years, bazi_rows):
    o = []
    o.append("# 三盘逐年时间线 · %s · %s · %d–%d" % (label, hyp.id, years[0], years[-1]))
    o.append("")
    o.append("> 三盘各走各的边界，不强行对齐：八字流年自**立春**起、大运按起运日；紫微流年自**正月初一**起、"
             "大限按**虚岁**；吠陀按 Vimshottari **精确日期**（下表取年中 7/1 的运，年内切换另列）。"
             "表中只有事实；“某路无信号”是零信息，不是反证。")
    o.append("")
    zy = {y["year"]: y for y in zw["years"]}
    o.append("| 年 | 虚岁 | 八字 大运·流年 | 紫微 大限命宫·流年命宫 | 吠陀 MD·AD（7/1） |")
    o.append("|---|---|---|---|---|")
    vd = {}
    for y in years:
        r = bazi_rows[y]
        z = zy[y]
        da = V.dasha_at(chart, date(y, 7, 1))
        vd[y] = da
        o.append("| %d | %d | %s%s·%s | %s→%s · %s | %s·%s |" % (
            y, z["nominalAge"], r["dayun"] or "童限",
            ("(%s交)" % r["dayun_switch"][5:10]) if r["dayun_switch"] else "", r["ganzhi"],
            z["decadal"]["stem"] + z["decadal"]["branch"], z["decadal"]["natalPalace"], z["yearly"]["natalPalace"],
            V.PLANET_CN.get(da.get("md"), "?"), V.PLANET_CN.get(da.get("ad"), "?")))
    o.append("")
    o.append("## 逐年事实")
    o.append("")
    for y in years:
        r, z, da = bazi_rows[y], zy[y], vd[y]
        o.append("### %d 年（虚岁 %d）" % (y, z["nominalAge"]))
        o.append("")
        o.append("- **八字**：大运 %s · 流年 **%s**（干%s/支%s，%s 起）；流年对原局：%s；岁运：%s%s" % (
            r["dayun"] or "童限", r["ganzhi"], r["gan_ss"], r["zhi_ss"], r["from"],
            _j(r["natal_rel"]), r["vs_dayun"], ("；⚑ " + r["dayun_switch"]) if r["dayun_switch"] else ""))
        dz = z["decadal"]
        o.append("- **紫微**：大限 %s%s（%s–%s 岁）命宫落本命**%s**；大限四化 %s" % (
            dz["stem"], dz["branch"], dz["range"][0] if dz["range"] else "?", dz["range"][1] if dz["range"] else "?",
            dz["natalPalace"], _mut(dz["mutagen"])))
        yz = z["yearly"]
        o.append("  - 流年 %s%s 命宫落本命**%s**；流年四化 %s；小限 %s" % (
            yz["stem"], yz["branch"], yz["natalPalace"], _mut(yz["mutagen"]), z["smallLimit"]["natalPalace"]))
        ov = _overlay(yz, dz)
        if ov:
            o.append("  - 叠宫（流年宫=本命宫/同位大限宫）：%s" % ov)
        fk = _flow_key(yz["flowStars"])
        if fk:
            o.append("  - 流曜：%s" % fk)
        if da:
            o.append("- **吠陀**：MD %s / AD %s（%s→%s）" % (
                V.lord_info(chart, da["md"]), V.lord_info(chart, da["ad"]), da["ad_span"][0], da["ad_span"][1]))
        ads = [a for a in V.periods_between(chart, date(y, 1, 1), date(y + 1, 1, 1), "ad")]
        if len(ads) > 1:
            o.append("  - 年内 AD 切换：%s" % "；".join(
                "%s-%s 自 %s" % (V.PLANET_CN[a["md"]], V.PLANET_CN[a["ad"]], a["start"]) for a in ads[1:]))
        tr = V.transit_at(chart, date(y, 7, 1), ("Jupiter", "Saturn", "Rahu"))
        o.append("  - 过运(7/1)：木星 %s 上升起%d/月亮起%d；土星 %s %d/%d%s；罗睺 %s %d/%d；%s" % (
            V.SIGN_CN[tr["Jupiter"]["sign"]], tr["Jupiter"]["h_lagna"], tr["Jupiter"]["h_moon"],
            V.SIGN_CN[tr["Saturn"]["sign"]], tr["Saturn"]["h_lagna"], tr["Saturn"]["h_moon"],
            "(逆)" if tr["Saturn"]["retro"] else "",
            V.SIGN_CN[tr["Rahu"]["sign"]], tr["Rahu"]["h_lagna"], tr["Rahu"]["h_moon"],
            ("Sade Sati " + tr["sade_sati"]) if tr["sade_sati"] else
            ("土星过月亮第8座" if tr["ashtama_shani"] else "无 Sade Sati")))
        ing = V.ingresses(chart, date(y, 1, 1), date(y + 1, 1, 1))
        if ing:
            o.append("  - 换座：%s" % "；".join(
                "%s %s→%s(%s，上升起%d宫)" % (V.PLANET_CN[i["planet"]], V.SIGN_CN[i["from"]], V.SIGN_CN[i["to"]],
                                          i["date"], i["h_lagna"]) for i in ing))
        o.append("")
    return "\n".join(o)


# ───────────────────────────── 流月 ─────────────────────────────

def months_md(label, hyp, year, liuyue, zw, chart, ln):
    o = []
    o.append("# %d 年流月三盘 · %s · %s" % (year, label, hyp.id))
    o.append("")
    o.append("> 流年八字 **%s**（%s 起，大运 %s，岁运 %s）。三盘的“月”边界不同：八字=节气月、紫微=农历月、"
             "吠陀=三级运(PD)精确日期 + 过运。先看大运/大限/MD 定基调，再看流年，最后才看流月。"
             % (ln["ganzhi"], ln["from"], ln["dayun"] or "童限", ln["vs_dayun"]))
    o.append("")
    o.append("## 八字流月（节气月）")
    o.append("")
    o.append("| 节 | 起止 | 干支 | 干十神 | 支十神 | 对原局 | 对流年 |")
    o.append("|---|---|---|---|---|---|---|")
    for r in liuyue:
        o.append("| %s%s | %s→%s | %s | %s | %s | %s | %s |" % (
            "（上年）" if r.get("prev") else "", r["jie"], r["from"][5:], r["to"][5:], r["ganzhi"], r["gan_ss"], r["zhi_ss"], _j(r["natal_rel"]),
            r["vs_liunian"]))
    o.append("")
    o.append("## 紫微流月（农历月）")
    o.append("")
    cur = [mm for mm in zw.get("months", []) if not mm.get("prev")]
    if cur:
        y0 = cur[0]["yearly"]
        o.append("流年 %s%s 命宫落本命 %s。" % (y0["stem"], y0["branch"], y0["natalPalace"]))
        o.append("")
    o.append("| 农历月 | 起止 | 流月干支 | 流月命宫落本命 | 流月四化 |")
    o.append("|---|---|---|---|---|")
    for mm in zw.get("months", []):
        mo = mm["monthly"]
        o.append("| %s%s | %s→%s | %s%s | %s | %s |" % (
            "（上年）" if mm.get("prev") else "", mm["key"], mm["from"][5:], mm["to"][5:], mo["stem"], mo["branch"], mo["natalPalace"], _mut(mo["mutagen"])))
    o.append("")
    o.append("## 吠陀三级运（PD）")
    o.append("")
    o.append("| MD-AD-PD | 起 | 止 | PD 星落宫/主管宫 |")
    o.append("|---|---|---|---|")
    pds = V.periods_between(chart, date(year, 1, 1), date(year + 1, 1, 1), "pd")
    for p in pds:
        o.append("| %s-%s-%s | %s | %s | %s |" % (
            V.PLANET_CN[p["md"]], V.PLANET_CN[p["ad"]], V.PLANET_CN[p["pd"]], p["start"], p["end"],
            V.lord_info(chart, p["pd"])))
    o.append("")
    o.append("## 吠陀月中过运（每月 15 日；宫位=上升起/月亮起）")
    o.append("")
    o.append("| 公历月 | 太阳 | 火星 | 木星 | 土星 | 罗睺/计都 |")
    o.append("|---|---|---|---|---|---|")
    for mth in range(1, 13):
        t = V.transit_at(chart, date(year, mth, 15))
        cell = lambda n: "%s %d/%d%s" % (V.SIGN_CN[t[n]["sign"]], t[n]["h_lagna"], t[n]["h_moon"],
                                          "R" if t[n]["retro"] else "")
        o.append("| %d月 | %s | %s | %s | %s | %s / %s |" % (
            mth, cell("Sun"), cell("Mars"), cell("Jupiter"), cell("Saturn"), cell("Rahu"), cell("Ketu")))
    ing = V.ingresses(chart, date(year, 1, 1), date(year + 1, 1, 1), ("Mars", "Jupiter", "Saturn", "Rahu"))
    if ing:
        o.append("")
        o.append("换座：" + "；".join("%s %s→%s（%s，上升起%d宫）" % (
            V.PLANET_CN[i["planet"]], V.SIGN_CN[i["from"]], V.SIGN_CN[i["to"]], i["date"], i["h_lagna"]) for i in ing))
    o.append("")
    o.append("## 公历月对照（取每月 15 日所在单元）")
    o.append("")
    o.append("| 公历月 | 八字流月 | 紫微流月 | 吠陀 PD |")
    o.append("|---|---|---|---|")
    for mth in range(1, 13):
        d = date(year, mth, 15).isoformat()
        bz = next((r for r in liuyue if r["from"] <= d < r["to"]), None)
        zm = next((x for x in zw.get("months", []) if x["from"] <= d < x["to"]), None)
        da = V.dasha_at(chart, date(year, mth, 15))
        o.append("| %d月 | %s | %s | %s |" % (
            mth, ("%s(%s/%s)" % (bz["ganzhi"], bz["gan_ss"], bz["zhi_ss"])) if bz else "—",
            ("%s→%s" % (zm["key"], zm["monthly"]["natalPalace"])) if zm else "—",
            "%s-%s-%s" % (V.PLANET_CN.get(da.get("md"), "?"), V.PLANET_CN.get(da.get("ad"), "?"),
                          V.PLANET_CN.get(da.get("pd"), "?")) if da else "—"))
    o.append("")
    return "\n".join(o)
