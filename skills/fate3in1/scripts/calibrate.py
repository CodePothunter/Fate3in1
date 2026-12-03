#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Part of Fate3in1. Copyright (C) 2026 Fate3in1 contributors.
# SPDX-License-Identifier: AGPL-3.0-only
"""对轨（calibration）：用命主的真实经历检验盘面，再决定信哪套盘、信到什么程度。

  diff      列出候选起盘假设在哪些年份「事实不同」——只有这些年份的问题有区分力
  register  预注册一条对轨问题与各假设的预测（写入 ledger.json，SHA-256 封存）
  answer    记录命主回答与各假设的命中情况（只能回答已注册、未回答的问题）
  score     汇总命中，完整性校验，给出是否可以定盘

铁律：先写预测，后问命主。听完答案再补的“预测”不计分——这是本工具存在的理由。
"""
import argparse
import hashlib
import json
import os
import sys
from datetime import date, datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import die as _die, ensure_venv, read_json, write_json, write_text  # noqa: E402

ensure_venv()

import bazi as B  # noqa: E402
import chart as C  # noqa: E402
import vedic as V  # noqa: E402
import ziwei as Z  # noqa: E402

OUTCOMES = ("hit", "partial", "miss", "na")


def die(msg):
    _die(msg, doctor_hint=False)


# ───────────────────────────── diff ─────────────────────────────

def _facts(b, h, years, as_of, year_divide="normal"):
    nat = B.natal(h.bj_time, h.zhi_time, b.gender, h.zi_rule)
    zw = Z.chart(h, b.gender, years=years, year_divide=year_divide)
    ch = V.full_chart(h, b.place, datetime(as_of.year, as_of.month, as_of.day, 12, tzinfo=timezone.utc))
    zy = {y["year"]: y for y in zw["years"]}
    out = {}
    for y in years:
        ln = B.liunian(nat, y)
        z = zy[y]
        da = V.dasha_at(ch, date(y, 7, 1))
        tr = V.transit_at(ch, date(y, 7, 1), ("Jupiter", "Saturn"))
        out[y] = {
            "八字·流年对原局": "、".join(ln["natal_rel"]) or "—",
            "八字·大运": (ln["dayun"] or "童限") + ((" ⚑" + ln["dayun_switch"]) if ln["dayun_switch"] else ""),
            "紫微·大限命宫": z["decadal"]["natalPalace"],
            "紫微·流年命宫": z["yearly"]["natalPalace"],
            "紫微·流年忌入": next(m["palace"] for m in z["yearly"]["mutagen"] if m["mutagen"] == "忌"),
            "紫微·大限忌入": next(m["palace"] for m in z["decadal"]["mutagen"] if m["mutagen"] == "忌"),
            "吠陀·MD/AD": "%s/%s" % (V.lord_info(ch, da["md"]), V.lord_info(ch, da["ad"])) if da else "—",
            "吠陀·土星过运宫": str(tr["Saturn"]["h_lagna"]),
            "吠陀·木星过运宫": str(tr["Jupiter"]["h_lagna"]),
        }
    return out


def cmd_diff(a):
    ns, b = C._load_birth(a.case)
    hyps = C._hypotheses(b, a.case)
    ids = a.hyps.split(",") if a.hyps else [h.id for h in hyps]
    sel = [h for h in hyps if h.id in ids]
    if len(sel) < 2:
        die("diff 至少需要两个假设（当前：%s）" % ",".join(h.id for h in sel))
    years = list(range(a.year_from, a.year_to + 1))
    as_of = date.fromisoformat(a.as_of) if a.as_of else date.today()
    yd = getattr(ns, "ziwei_year_divide", None) or "normal"
    facts = {h.id: _facts(b, h, years, as_of, yd) for h in sel}
    o = ["# 起盘假设差异表 · %s · %s" % (ns.label, " vs ".join(ids)), "",
         "只列出各假设事实**不同**的格子。差异集中的年份才是好的对轨年份；"
         "所有假设都相同的年份，问了也分不出哪套盘对。", ""]
    n_years = 0
    for y in years:
        keys = [k for k in facts[sel[0].id][y] if len({facts[h.id][y][k] for h in sel}) > 1]
        if not keys:
            continue
        n_years += 1
        o.append("## %d" % y)
        o.append("")
        o.append("| 项 | " + " | ".join(h.id for h in sel) + " |")
        o.append("|---|" + "---|" * len(sel))
        for k in keys:
            o.append("| %s | %s |" % (k, " | ".join(facts[h.id][y][k] for h in sel)))
        o.append("")
    if not n_years:
        o.append("（所选年份内各假设的上述事实完全相同：这些假设在年度层面不可区分。"
                 "改问本命层面的差异——如紫微命宫主星/吠陀上升所主的体貌性格——或扩大年份范围。）")
    out = os.path.join(a.case, "diff_%s_%d-%d.md" % ("-".join(ids), a.year_from, a.year_to))
    write_text(out, "\n".join(o) + "\n")
    print("→ %s（%d 个有差异的年份）" % (out, n_years))
    return 0


# ───────────────────────────── ledger ─────────────────────────────

def _ledger_path(case):
    return os.path.join(case, "ledger.json")


def _load_ledger(case):
    p = _ledger_path(case)
    return read_json(p) if os.path.isfile(p) else {"probes": []}


GENESIS = "0" * 64


def _h(obj):
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def _seal(probe):
    """预测封存：含上一题哈希（链式），删改任何一题都会让其后整条链失效。"""
    return _h({k: probe.get(k) for k in ("id", "prev", "registered_at", "when", "domain", "question",
                                         "predictions", "fingerprints")})


def _seal_answer(probe):
    return _h({"probe": probe["sha256"], "answer": {k: probe["answer"][k] for k in ("recorded_at", "text", "outcome")}})


def _current_hyps(case):
    """natal 写出的当前起盘假设 {id: fingerprint}。"""
    p = os.path.join(case, "hypotheses.json")
    if not os.path.isfile(p):
        die("案例目录缺 hypotheses.json：先跑 chart.py natal")
    return {h["id"]: h["fingerprint"] for h in read_json(p)}


def head(led):
    return led["probes"][-1]["sha256"] if led["probes"] else GENESIS


def cmd_register(a):
    led = _load_ledger(a.case)
    hyps = _current_hyps(a.case)
    preds = {}
    for item in a.predict:
        hid, _, rest = item.partition("=")
        if not rest.strip():
            die("--predict 格式：H1=预测内容（每个假设一条）")
        if hid.strip() not in hyps:
            die("未知假设 %s（当前假设：%s）" % (hid.strip(), ",".join(hyps)))
        preds[hid.strip()] = rest.strip()
    if not preds:
        die("至少给一条 --predict")
    if set(preds) != set(hyps) and not a.subset:
        die("预测未覆盖全部当前假设（缺 %s）。若已有假设被对轨排除、只在部分假设间出题，加 --subset"
            % ",".join(sorted(set(hyps) - set(preds))))
    pid = "P%d" % (len(led["probes"]) + 1)
    probe = {"id": pid, "prev": head(led), "registered_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "when": a.when, "domain": a.domain, "question": a.question, "predictions": preds,
             "fingerprints": {h: hyps[h] for h in preds}}
    probe["sha256"] = _seal(probe)
    led["probes"].append(probe)
    write_json(_ledger_path(a.case), led)
    print("已注册 %s。台账链头：%s（建议把它记在台账之外，如聊天记录或报告里）" % (pid, probe["sha256"][:16]))
    print("现在可以去问命主了：%s" % a.question)
    return 0


def cmd_answer(a):
    led = _load_ledger(a.case)
    problems = verify(led, _current_hyps(a.case))
    probe = next((p for p in led["probes"] if p["id"] == a.probe), None)
    if probe is None:
        die("没有已注册的问题 %s——先 register 再问。没有预注册的问题不计分。" % a.probe)
    bad = [x for x in problems if x.startswith(a.probe + " ")]
    if bad:
        die("；".join(bad))
    if probe.get("answer"):
        die("%s 已有回答，不得覆盖（如确需更正，另注册新问题）" % a.probe)
    outcome = {}
    for item in a.outcome.split(","):
        hid, _, val = item.partition("=")
        if val not in OUTCOMES:
            die("outcome 取值必须是 %s：%s" % ("/".join(OUTCOMES), item))
        outcome[hid.strip()] = val
    if set(outcome) != set(probe["predictions"]):
        die("outcome 必须恰好覆盖该题有预测的假设 %s（收到 %s）"
            % (",".join(sorted(probe["predictions"])), ",".join(sorted(outcome))))
    probe["answer"] = {"recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                       "text": a.text, "outcome": outcome}
    probe["answer"]["sha256"] = _seal_answer(probe)
    write_json(_ledger_path(a.case), led)
    print("已记录 %s：%s" % (a.probe, outcome))
    return 0


def verify(led, hyps):
    """完整性检查，返回问题列表（每条以题号开头）。断链处及其后的题全部作废。"""
    problems = []
    prev, broken = GENESIS, False
    for i, p in enumerate(led["probes"], 1):
        pid = p.get("id", "P?")
        if broken:
            problems.append("%s 位于断链之后：作废" % pid)
            continue
        if pid != "P%d" % i or p.get("prev") != prev or _seal(p) != p.get("sha256"):
            problems.append("%s 哈希链断裂、题号不连续或预测被改动：该题及其后各题作废" % pid)
            broken = True
            continue
        prev = p["sha256"]
        for hid, fp in (p.get("fingerprints") or {}).items():
            if hyps.get(hid) != fp:
                problems.append("%s 的 %s 指纹与当前起盘不符（出生信息或口径已改）：作废" % (pid, hid))
                break
        ans = p.get("answer")
        if ans:
            if ans.get("sha256") != _seal_answer(p):
                problems.append("%s 回答被改动：作废" % pid)
            elif ans["recorded_at"] < p["registered_at"]:
                problems.append("%s 回答早于注册：作废" % pid)
            elif set(ans["outcome"]) != set(p["predictions"]):
                problems.append("%s 回答的假设与预测不一致：作废" % pid)
    return problems


def tally(led, hyps=None):
    """统计每个假设的命中；区分「有区分力」的问题（各假设预测文本不同）。

    hyps 为 None 时不做指纹校验（单元测试用）。"""
    problems = verify(led, hyps) if hyps is not None else verify_no_fp(led)
    void = {x.split(" ")[0] for x in problems}
    t = {}
    for p in led["probes"]:
        ans = p.get("answer")
        if not ans or p["id"] in void:
            continue
        discriminating = len({v.strip() for v in p["predictions"].values()}) > 1
        for hid, res in ans["outcome"].items():
            r = t.setdefault(hid, {"hit": 0, "partial": 0, "miss": 0, "na": 0,
                                   "disc_hit": 0, "disc_partial": 0, "disc_miss": 0,
                                   "disc_total": 0})
            r[res] += 1
            if discriminating and res != "na":
                r["disc_total"] += 1
                if res == "hit":
                    r["disc_hit"] += 1
                elif res == "partial":
                    r["disc_partial"] += 1
                elif res == "miss":
                    r["disc_miss"] += 1
    return t, problems


def verify_no_fp(led):
    fps = {}
    for p in led["probes"]:
        fps.update(p.get("fingerprints") or {})
    return verify(led, fps)


MIN_DISC = 3        # 至少几道区分题才允许定盘
MIN_LEAD = 2.0      # 领先者区分题得分须比第二名高出的分数
MAX_LEADER_MISS = 1  # 领先者自身区分题未中上限
MAX_DISC = 8        # 问满这么多道区分题仍分不开 → 不可分


def disc_score(r: dict) -> float:
    """区分题得分：命中 1，部分命中 0.5。"""
    return r.get("disc_hit", 0) + 0.5 * r.get("disc_partial", 0)


def decide(t: dict) -> dict:
    """依据对轨台账判定能否采信某一起盘假设（规则同 reference/calibration.md §5）。

    t: {假设ID: {"hit","partial","miss","na","disc_hit","disc_partial","disc_miss","disc_total"}}
       disc_* 只统计「各假设预测不同」的问题——只有它们能区分盘。
    返回: {"verdict": "adopt"|"continue"|"inconclusive", "hypothesis": "H1"|None, "reason": str}
    """
    if not t:
        return {"verdict": "continue", "hypothesis": None, "reason": "尚无已回答的对轨题"}
    if len(t) == 1:
        hid = next(iter(t))
        return {"verdict": "adopt", "hypothesis": hid,
                "reason": "只有一个起盘假设：对轨用于校准解读而非定盘，命中率见上表"}
    ranked = sorted(t.items(), key=lambda kv: (disc_score(kv[1]), -kv[1]["disc_miss"]), reverse=True)
    (lid, lr), (rid, rr) = ranked[0], ranked[1]
    n_disc = max(r["disc_total"] for r in t.values())
    lead = disc_score(lr) - disc_score(rr)
    facts = "区分题 %d 道；%s 得分 %.1f（未中 %d），次席 %s 得分 %.1f，领先 %.1f" % (
        n_disc, lid, disc_score(lr), lr["disc_miss"], rid, disc_score(rr), lead)
    if n_disc >= MIN_DISC and lead >= MIN_LEAD and lr["disc_miss"] <= MAX_LEADER_MISS:
        return {"verdict": "adopt", "hypothesis": lid, "reason": facts}
    if n_disc >= MAX_DISC:
        return {"verdict": "inconclusive", "hypothesis": None,
                "reason": facts + "；已问满 %d 道仍分不开：推演时各假设并列，只在一致处给明确结论" % MAX_DISC}
    need = []
    if n_disc < MIN_DISC:
        need.append("区分题不足 %d 道" % MIN_DISC)
    if lead < MIN_LEAD:
        need.append("领先不足 %.0f 分" % MIN_LEAD)
    if lr["disc_miss"] > MAX_LEADER_MISS:
        need.append("领先者未中超过 %d 道" % MAX_LEADER_MISS)
    return {"verdict": "continue", "hypothesis": None, "reason": facts + "；" + "、".join(need) + "，继续出区分题"}


def cmd_score(a):
    led = _load_ledger(a.case)
    t, problems = tally(led, _current_hyps(a.case))
    o = ["# 对轨台账汇总 · %s" % os.path.basename(os.path.normpath(a.case)), "",
         "- 台账链头：`%s`（与注册时记下的链头比对，可发现整题删除重注册）" % head(led)[:16]]
    for p in problems:
        o.append("- ⚠️ %s" % p)
    o.append("")
    o.append("| 假设 | 命中 | 部分 | 未中 | 不适用 | 区分题 命中/部分/未中/总数 | 区分题得分 |")
    o.append("|---|---|---|---|---|---|---|")
    for hid in sorted(t):
        r = t[hid]
        o.append("| %s | %d | %d | %d | %d | %d / %d / %d / %d | %.1f |" % (
            hid, r["hit"], r["partial"], r["miss"], r["na"], r["disc_hit"], r["disc_partial"],
            r["disc_miss"], r["disc_total"], disc_score(r)))
    o.append("")
    v = decide(t)
    o.append("- 判定：**%s**%s；%s" % (v["verdict"], (" → " + v["hypothesis"]) if v.get("hypothesis") else "",
                                     v["reason"]))
    o.append("")
    o.append("## 明细")
    o.append("")
    for p in led["probes"]:
        ans = p.get("answer") or {}
        o.append("- **%s** [%s·%s] %s" % (p["id"], p["when"], p["domain"], p["question"]))
        for hid, pr in p["predictions"].items():
            o.append("  - %s 预测：%s → %s" % (hid, pr, (ans.get("outcome") or {}).get(hid, "待问")))
        if ans:
            o.append("  - 命主：%s" % ans["text"])
    text = "\n".join(o) + "\n"
    write_text(os.path.join(a.case, "calibration.md"), text)
    print(text)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("diff")
    d.add_argument("--case", required=True)
    d.add_argument("--hyps", default=None, help="逗号分隔，默认全部")
    d.add_argument("--from", dest="year_from", type=int, required=True)
    d.add_argument("--to", dest="year_to", type=int, required=True)
    d.add_argument("--as-of", dest="as_of", default=None)
    d.set_defaults(func=cmd_diff)
    r = sub.add_parser("register")
    r.add_argument("--case", required=True)
    r.add_argument("--when", required=True, help="问题指向的时间，如 2014 或 2014-08 或 本命")
    r.add_argument("--domain", required=True, help="事业/财务/婚恋/家宅六亲/健康/迁移/学业/子女/性格体貌")
    r.add_argument("--question", required=True, help="要问命主的原话（开放式、不暗示答案）")
    r.add_argument("--predict", action="append", default=[], help="H1=该假设的预测（可多次）")
    r.add_argument("--subset", action="store_true", help="只对部分当前假设出题（其余已被排除时）")
    r.set_defaults(func=cmd_register)
    s = sub.add_parser("answer")
    s.add_argument("--case", required=True)
    s.add_argument("--probe", required=True)
    s.add_argument("--text", required=True, help="命主回答原话")
    s.add_argument("--outcome", required=True, help="H1=hit,H2=miss（hit/partial/miss/na）")
    s.set_defaults(func=cmd_answer)
    c = sub.add_parser("score")
    c.add_argument("--case", required=True)
    c.set_defaults(func=cmd_score)
    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
