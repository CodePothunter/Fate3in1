# -*- coding: utf-8 -*-
# Part of Fate3in1. Copyright (C) 2026 Fate3in1 contributors.
# SPDX-License-Identifier: AGPL-3.0-only
"""运行：skills/fate3in1/.venv/bin/python -m unittest discover -s tests -v

金标准期望值的核对方式见 scripts/doctor.py 文档字符串。
"""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "skills", "fate3in1", "scripts")
sys.path.insert(0, SCRIPTS)

import birth as BR  # noqa: E402
import bazi as B  # noqa: E402

HAS_NODE = shutil.which("node") is not None


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def golden_birth(**kw):
    args = dict(y=1990, m=3, d=15, hour=14, minute=30, gender="M", place=BR.resolve_place("北京"),
                uncertainty_min=0)
    args.update(kw)
    return BR.BirthInput(**args)


class TestBirth(unittest.TestCase):
    def test_equation_of_time_range(self):
        for doy in range(0, 366, 7):
            v = BR.equation_of_time_minutes(datetime(2001, 1, 1, 12, tzinfo=timezone.utc) + timedelta(days=doy))
            self.assertTrue(-15.0 < v < 17.5, v)
        # 11 月初为全年最大正值（约 +16 分钟）
        self.assertGreater(BR.equation_of_time_minutes(datetime(2001, 11, 3, 12, tzinfo=timezone.utc)), 15.5)

    def test_zhi_mapping(self):
        self.assertEqual(BR.zhi_of(datetime(2000, 1, 1, 23, 10)), "子")
        self.assertEqual(BR.zhi_of(datetime(2000, 1, 1, 0, 50)), "子")
        self.assertEqual(BR.zhi_of(datetime(2000, 1, 1, 1, 0)), "丑")
        self.assertEqual(BR.zhi_of(datetime(2000, 1, 1, 12, 59)), "午")
        self.assertEqual(BR.ziwei_time_index(datetime(2000, 1, 1, 23, 30)), 12)
        self.assertEqual(BR.ziwei_time_index(datetime(2000, 1, 1, 0, 30)), 0)

    def test_unknown_place_fails_hard(self):
        with self.assertRaises(ValueError):
            BR.resolve_place("不存在的地方")

    def test_true_solar_offset_beijing(self):
        b = golden_birth()
        h = BR.build_hypotheses(b)[0]
        # 北京 116.41°E → 经度差 −14.4 分钟；3 月中旬时差约 −9 分钟
        delta = (h.zhi_time - datetime(1990, 3, 15, 14, 30)).total_seconds() / 60
        self.assertAlmostEqual(delta, -23.7, delta=1.5)

    def test_dst_expands_two_readings(self):
        b = golden_birth(y=1988, m=7, d=10, hour=10, minute=30, gender="F", place=BR.resolve_place("上海"))
        hyps = BR.build_hypotheses(b)
        readings = {h.dst_reading for h in hyps}
        self.assertEqual(readings, {"as_recorded", "recorded_was_standard"})
        inst = sorted(h.instant_utc for h in hyps)
        self.assertEqual(inst[-1] - inst[0], timedelta(hours=1))

    def test_dst_off_single(self):
        b = golden_birth(y=1988, m=7, d=10, hour=10, minute=30, place=BR.resolve_place("上海"), dst="off")
        self.assertEqual({h.dst_reading for h in BR.build_hypotheses(b)}, {"recorded_was_standard"})

    def test_late_zi_rules(self):
        b = golden_birth(y=1995, m=11, d=20, hour=23, minute=40, zhi_basis="clock", zi_rule="both")
        hyps = BR.build_hypotheses(b)
        self.assertEqual({h.zi_rule for h in hyps}, {"late_zi_next_day", "late_zi_same_day"})
        pillars = {B.natal(h.bj_time, h.zhi_time, "M", h.zi_rule)["bazi"].split()[2] for h in hyps}
        self.assertEqual(len(pillars), 2, "两种晚子规则应得到不同日柱")

    def test_window_crossing_boundary(self):
        # 乌鲁木齐用北京时间，真太阳时约晚 2 小时；09:10±30 跨卯/辰
        b = golden_birth(y=2000, m=5, d=5, hour=9, minute=10, uncertainty_min=30,
                         place=BR.resolve_place("乌鲁木齐"))
        zhis = {h.zhi for h in BR.build_hypotheses(b)}
        self.assertEqual(zhis, {"卯", "辰"})


    def test_clock_basis_respects_dst(self):
        # 审查发现 #3：夏令时读法下，钟表时口径必须先拨回一小时
        b = golden_birth(y=1990, m=7, d=1, hour=13, minute=30, place=BR.resolve_place("上海"), zhi_basis="clock")
        got = {h.dst_reading: h.zhi for h in BR.build_hypotheses(b)}
        self.assertEqual(got, {"as_recorded": "午", "recorded_was_standard": "未"})

    def test_nonexistent_local_time(self):
        # 审查发现 #5：上海 1990-04-15 02:00 拨到 03:00，02:30 不存在
        b = golden_birth(y=1990, m=4, d=15, hour=2, minute=30, place=BR.resolve_place("上海"))
        hyps = BR.build_hypotheses(b)
        self.assertEqual([h.dst_reading for h in hyps], ["nonexistent_as_standard"])
        self.assertEqual(hyps[0].instant_utc, datetime(1990, 4, 14, 18, 30, tzinfo=timezone.utc))

    def test_place_friendly_inputs(self):
        self.assertEqual(BR.resolve_place("廣州").source, "table:广州")            # 繁体
        self.assertEqual(BR.resolve_place("广东佛山").source, "table:佛山")        # 省+市取更具体的
        self.assertTrue(BR.resolve_place("广东").source.startswith("region:广东→广州"))  # 只到省
        self.assertEqual(BR.resolve_place("吉林市").source, "table:吉林市")
        self.assertTrue(BR.resolve_place("吉林省").source.startswith("region:吉林省→长春"))
        with self.assertRaises(ValueError):                                       # 不联网时查不到就报错
            BR.resolve_place("某个不存在的小镇")

    def test_place_ambiguity(self):
        with self.assertRaises(ValueError):
            BR.resolve_place("南")
        self.assertEqual(BR.resolve_place("广东广州").source, "table:广州")

    def test_named_zhi_is_used_verbatim(self):
        # 命主报「午时」：八字/紫微必须是午时，不得因真太阳时换算漂到巳时
        b = golden_birth(y=2001, m=8, d=8, hour=None, minute=0, zhi_only="午",
                         place=BR.resolve_place("", 31.23, 121.47, "Asia/Shanghai"))
        self.assertEqual({h.zhi for h in BR.build_hypotheses(b)}, {"午"})

    def test_zi_must_be_early_or_late(self):
        b = golden_birth(hour=None, zhi_only="子")
        with self.assertRaises(ValueError):
            BR.build_hypotheses(b)
        early = BR.build_hypotheses(golden_birth(hour=None, zhi_only="早子"))
        late = BR.build_hypotheses(golden_birth(hour=None, zhi_only="晚子"))
        self.assertTrue(all(h.zhi_time.hour == 0 for h in early))
        self.assertTrue(all(h.zhi_time.hour == 23 for h in late))


class TestBazi(unittest.TestCase):
    def setUp(self):
        h = BR.build_hypotheses(golden_birth())[0]
        self.nat = B.natal(h.bj_time, h.zhi_time, "M")

    def test_golden_pillars(self):
        self.assertEqual(self.nat["bazi"], "庚午 己卯 己卯 辛未")
        self.assertEqual(self.nat["day_master"], "己")

    def test_day_pillar_arithmetic(self):
        G, Z = "甲乙丙丁戊己庚辛壬癸", "子丑寅卯辰巳午未申酉戌亥"
        for d in (date(1949, 10, 1), date(1990, 3, 15), date(2000, 1, 1), date(2024, 2, 29)):
            n = (d - date(1900, 1, 1)).days
            i = (10 + n) % 60      # 1900-01-01 = 甲戌
            nat = B.natal(datetime(d.year, d.month, d.day, 12), datetime(d.year, d.month, d.day, 12), "F")
            self.assertEqual(nat["bazi"].split()[2], G[i % 10] + Z[i % 12], d)

    def test_dayun(self):
        dy = self.nat["dayun"]
        self.assertEqual(dy[1]["ganzhi"], "庚辰")
        self.assertTrue(dy[1]["start_date"].startswith("1997-02"))
        for a, b in zip(dy[1:], dy[2:]):
            self.assertEqual(b["start_year"], a["start_year"] + 10)

    def test_derived_fields_use_final_pillars(self):
        # 审查发现 #2：纽约出生，日柱取真太阳时日；星运/胎元/命宫必须由最终四柱算
        b = golden_birth(y=2000, m=2, d=4, hour=10, minute=0, place=BR.resolve_place("纽约"))
        h = BR.build_hypotheses(b)[0]
        nat = B.natal(h.bj_time, h.zhi_time, "M")
        p = nat["_pillars_raw"]
        self.assertEqual(nat["bazi"], "庚辰 戊寅 壬辰 乙巳")
        self.assertEqual(nat["dishi"], [B.dishi("壬", z) for _g, z in p])
        self.assertEqual(nat["dishi"][0], "墓")          # 壬水墓于辰
        self.assertEqual(nat["taiyuan"], "己巳")          # 戊寅 → 干进一、支进三
        self.assertTrue(any("立春" in w for w in nat["warnings"]))

    def test_dishi_taiyuan_minggong_match_lunar_python(self):
        import random
        from lunar_python import Solar
        rnd = random.Random(11)
        for _ in range(500):
            ec = Solar.fromYmdHms(rnd.randint(1930, 2040), rnd.randint(1, 12), rnd.randint(1, 28),
                                  rnd.randint(0, 23), rnd.randint(0, 59), 0).getLunar().getEightChar()
            ec.setSect(1)
            dg = ec.getDayGan()
            self.assertEqual([B.dishi(dg, z) for z in (ec.getYearZhi(), ec.getMonthZhi(), ec.getDayZhi(), ec.getTimeZhi())],
                             [ec.getYearDiShi(), ec.getMonthDiShi(), ec.getDayDiShi(), ec.getTimeDiShi()])
            self.assertEqual(B.taiyuan(ec.getMonth()), ec.getTaiYuan())
            self.assertEqual(B.minggong(ec.getYearGan(), ec.getMonthZhi(), ec.getTimeZhi()), ec.getMingGong())

    def test_liuyue_contiguous(self):
        ly = B.liuyue(self.nat, 2027)
        self.assertEqual(len(ly), 12)
        self.assertEqual(ly[0]["jie"], "立春")
        self.assertEqual(ly[-1]["jie"], "小寒")
        for a, b in zip(ly, ly[1:]):
            self.assertEqual(a["to"], b["from"])

    def test_relations(self):
        rel = B.zhi_relations("子", [("甲", "午"), ("乙", "丑"), ("丙", "卯"), ("丁", "子")])
        self.assertIn("冲年支午", rel)
        self.assertIn("合月支丑", rel)
        self.assertIn("伏吟时支", rel)
        self.assertIn("子卯刑", rel)
        self.assertEqual(B.pair_relation("丙午", "壬子"), "干冲、支冲")


class TestCandidates(unittest.TestCase):
    def test_parse(self):
        import chart as C
        got = C._parse_candidates("2003,2011-2012,33-35,4", 1961)
        self.assertEqual(got[0][1], [2003])
        self.assertEqual(got[1][1], [2011, 2012])
        self.assertEqual(got[2][1], [1993, 1994, 1995])      # 虚岁 33 = 1961+32
        self.assertEqual(got[3][1], [1964])


@unittest.skipUnless(HAS_NODE, "node 不可用")
class TestZiwei(unittest.TestCase):
    def test_golden(self):
        import ziwei as Z
        h = BR.build_hypotheses(golden_birth())[0]
        zw = Z.chart(h, "M", years=[2026], month_year=2027)
        ming = next(p for p in zw["palaces"] if p["name"] == "命宫")
        self.assertEqual(ming["stem"] + ming["branch"], "甲申")
        self.assertEqual(ming["major"][0]["name"], "贪狼")
        self.assertEqual(zw["meta"]["fiveElementsClass"], "水二局")
        self.assertEqual(zw["engine"]["version"], "2.6.5")
        self.assertEqual(zw["years"][0]["yearly"]["natalPalace"], "夫妻宫")
        cur = [m for m in zw["months"] if not m["prev"]]
        # 审查发现 #4：2025 闰六月，iztro 以十五/十六为界分属两宫
        zl = Z.chart(h, "M", month_year=2025)
        got = {m["key"]: m["monthly"]["natalPalace"] for m in zl["months"]}
        self.assertEqual((got["闰6月上"], got["闰6月下"]), (got["6月"], got["7月"]))
        self.assertGreaterEqual(len(cur), 12)
        for a, b in zip(zw["months"], zw["months"][1:]):
            self.assertEqual(a["to"], b["from"])

    def test_overlay(self):
        """叠宫：运限十二宫各落本命哪一宫，与运限命宫落点一致，且按宫序逆行排布。"""
        import ziwei as Z
        import render as R
        h = BR.build_hypotheses(golden_birth())[0]
        y = Z.chart(h, "M", years=[2026])["years"][0]
        for layer in ("yearly", "decadal"):
            ov = y[layer]["overlay"]
            self.assertEqual(len(ov), 12)
            self.assertEqual(len({e["natal"] for e in ov}), 12)
            self.assertEqual(len({e["flow"] for e in ov}), 12)
            by = {e["flow"]: e for e in ov}
            self.assertEqual(by["命宫"]["natal"], y[layer]["natalPalace"])
            self.assertEqual(by["兄弟宫"]["index"], (by["命宫"]["index"] - 1) % 12)
        # 立太极：以命宫为太极 = 恒等；配偶（夫妻宫）的疾厄 = 本命仆役宫；父母宫的夫妻 = 兄弟宫
        zw = Z.chart(h, "M")
        self.assertEqual(R.taiji(zw, "命宫"), {n: n for n in R.PALACE_ORDER})
        self.assertEqual(R.taiji(zw, "夫妻宫")["疾厄宫"], "仆役宫")
        self.assertEqual(R.taiji(zw, "父母宫")["夫妻宫"], "兄弟宫")
        self.assertEqual(len(R.ziwei_taiji_table(zw)), 4 + len(R.TAIJI_ROWS))
        line = R._overlay(y["yearly"], y["decadal"])
        self.assertTrue(line.startswith("流命=本命夫妻宫/大限"))
        self.assertEqual(line.count("；"), 11)


class TestVedic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import vedic as V
        cls.V = V
        b = golden_birth()
        cls.h = BR.build_hypotheses(b, lagna_fn=lambda i: V.lagna_sign(i, b.place.lat, b.place.lon))[0]
        cls.chart = V.full_chart(cls.h, b.place, datetime(2026, 12, 3, tzinfo=timezone.utc))

    def test_golden(self):
        self.assertEqual(self.h.lagna, "Cancer")
        self.assertEqual(self.chart["lagna"]["sign"], "Cancer")
        self.assertEqual(self.chart["planets"]["Moon"]["sign"], "Libra")
        self.assertEqual(sum(v["value"] for v in self.chart["sav_by_house"].values()), 337)

    def test_dasha_continuous(self):
        d = date(1995, 1, 1)
        while d < date(2040, 1, 1):
            self.assertTrue(self.V.dasha_at(self.chart, d), d)
            d += timedelta(days=17)
        pds = self.V.periods_between(self.chart, date(2027, 1, 1), date(2028, 1, 1), "pd")
        for a, b in zip(pds, pds[1:]):
            self.assertEqual(a["end"], b["start"])

    def test_transit_shape(self):
        t = self.V.transit_at(self.chart, date(2027, 6, 15))
        for n in ("Sun", "Mars", "Jupiter", "Saturn", "Rahu", "Ketu"):
            self.assertTrue(1 <= t[n]["h_lagna"] <= 12 and 1 <= t[n]["h_moon"] <= 12, n)
        self.assertEqual((V_SIGNS.index(t["Rahu"]["sign"]) + 6) % 12, V_SIGNS.index(t["Ketu"]["sign"]))

    def test_saturn_ingress_2025(self):
        ing = self.V.ingresses(self.chart, date(2025, 1, 1), date(2026, 1, 1), ("Saturn",))
        self.assertEqual([(i["from"], i["to"]) for i in ing], [("Aquarius", "Pisces")])


V_SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
           "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]


class TestQuick(unittest.TestCase):
    def test_quick_produces_everything(self):
        import chart as C
        d = tempfile.mkdtemp()
        try:
            with redirect_stdout(io.StringIO()):
                C.main(["quick", "--case", d, "--date", "1990-03-15", "--time", "14:30", "--uncertainty", "0",
                        "--gender", "M", "--place", "北京", "--as-of", "2026-12-03"])
            names = set(os.listdir(d))
            for f in ("natal_H1.md", "timeline_H1_2023-2031.md", "months_H1_2026.md", "months_H1_2027.md",
                      "vedic_H1_structured.md", "hypotheses.md"):
                self.assertIn(f, names)
        finally:
            shutil.rmtree(d)


class TestCalibrationLedger(unittest.TestCase):
    def setUp(self):
        import calibrate as CAL
        self.CAL = CAL
        self.dir = tempfile.mkdtemp()
        with open(os.path.join(self.dir, "hypotheses.json"), "w", encoding="utf-8") as f:
            json.dump([{"id": "H1", "fingerprint": "aaaa"}, {"id": "H2", "fingerprint": "bbbb"}], f)
        self.ledger = os.path.join(self.dir, "ledger.json")

    def tearDown(self):
        shutil.rmtree(self.dir)

    def _run(self, *argv):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return self.CAL.main(list(argv))

    def _reg(self, when="2018", h1="动", h2="静"):
        self._run("register", "--case", self.dir, "--when", when, "--domain", "迁移", "--question", "q",
                  "--predict", "H1=" + h1, "--predict", "H2=" + h2)

    def _tally(self):
        return self.CAL.tally(_load(self.ledger), {"H1": "aaaa", "H2": "bbbb"})

    def _edit(self, fn):
        led = _load(self.ledger)
        fn(led)
        with open(self.ledger, "w", encoding="utf-8") as f:
            json.dump(led, f, ensure_ascii=False)

    def test_register_answer_score(self):
        self._reg("2018", "动", "静")
        self._reg("2019", "动", "动")
        self._run("answer", "--case", self.dir, "--probe", "P1", "--text", "搬家", "--outcome", "H1=hit,H2=miss")
        self._run("answer", "--case", self.dir, "--probe", "P2", "--text", "换岗", "--outcome", "H1=hit,H2=hit")
        t, problems = self._tally()
        self.assertEqual(problems, [])
        self.assertEqual((t["H1"]["hit"], t["H1"]["disc_hit"], t["H1"]["disc_total"]), (2, 1, 1))
        self.assertEqual((t["H2"]["miss"], t["H2"]["disc_miss"]), (1, 1))

    def test_unregistered_answer_refused(self):
        with self.assertRaises(SystemExit):
            self._run("answer", "--case", self.dir, "--probe", "P9", "--text", "x", "--outcome", "H1=hit")

    def test_unknown_hypothesis_refused(self):
        with self.assertRaises(SystemExit):
            self._run("register", "--case", self.dir, "--when", "2018", "--domain", "迁移", "--question", "q",
                      "--predict", "H1=动", "--predict", "H3=静")

    def test_must_cover_all_hypotheses_unless_subset(self):
        with self.assertRaises(SystemExit):
            self._run("register", "--case", self.dir, "--when", "2018", "--domain", "迁移", "--question", "q",
                      "--predict", "H1=动")
        self._run("register", "--case", self.dir, "--when", "2018", "--domain", "迁移", "--question", "q",
                  "--predict", "H1=动", "--subset")

    def test_tampered_prediction_refused(self):
        self._reg()
        self._edit(lambda led: led["probes"][0]["predictions"].__setitem__("H1", "静"))
        with self.assertRaises(SystemExit):
            self._run("answer", "--case", self.dir, "--probe", "P1", "--text", "x", "--outcome", "H1=hit,H2=miss")

    def test_tampered_answer_voided(self):
        self._reg()
        self._run("answer", "--case", self.dir, "--probe", "P1", "--text", "x", "--outcome", "H1=miss,H2=hit")
        self._edit(lambda led: led["probes"][0]["answer"]["outcome"].update({"H1": "hit", "H2": "miss"}))
        t, problems = self._tally()
        self.assertTrue(any("回答被改动" in p for p in problems))
        self.assertEqual(t, {})

    def test_deleting_middle_probe_breaks_chain(self):
        self._reg("2016")
        self._reg("2017")
        self._reg("2018")
        self._edit(lambda led: led["probes"].pop(1))
        _t, problems = self._tally()
        self.assertTrue(any(p.startswith("P3") for p in problems))

    def test_outcome_must_match_predictions(self):
        self._reg()
        with self.assertRaises(SystemExit):
            self._run("answer", "--case", self.dir, "--probe", "P1", "--text", "x", "--outcome", "H1=hit")
        with self.assertRaises(SystemExit):
            self._run("answer", "--case", self.dir, "--probe", "P1", "--text", "x",
                      "--outcome", "H1=hit,H2=miss,H3=hit")

    def test_decide_rules(self):
        D = self.CAL.decide

        def r(h=0, p=0, m=0, total=None):
            total = h + p + m if total is None else total
            return {"hit": h, "partial": p, "miss": m, "na": 0, "disc_hit": h, "disc_partial": p,
                    "disc_miss": m, "disc_total": total}
        self.assertEqual(D({})["verdict"], "continue")
        self.assertEqual(D({"H1": r(1)})["verdict"], "adopt")                       # 单假设
        self.assertEqual(D({"H1": r(2), "H2": r(0, m=2)})["verdict"], "continue")    # 区分题不足 3
        v = D({"H1": r(3), "H2": r(0, m=3)})
        self.assertEqual((v["verdict"], v["hypothesis"]), ("adopt", "H1"))
        self.assertEqual(D({"H1": r(3, m=2), "H2": r(0, m=5, total=5)})["verdict"], "continue")  # 领先者未中 2
        self.assertEqual(D({"H1": r(2, p=1), "H2": r(1, m=2)})["verdict"], "continue")  # 领先 1.5 < 2
        self.assertEqual(D({"H1": r(4, p=1, m=3), "H2": r(4, m=4)})["verdict"], "inconclusive")  # 8 道仍分不开

    def test_changed_chart_voids_probe(self):
        self._reg()
        self._run("answer", "--case", self.dir, "--probe", "P1", "--text", "x", "--outcome", "H1=hit,H2=miss")
        t, problems = self.CAL.tally(_load(self.ledger), {"H1": "zzzz", "H2": "bbbb"})
        self.assertTrue(any("指纹" in p for p in problems))
        self.assertEqual(t, {})


class TestZhanMoment(unittest.TestCase):
    def setUp(self):
        import zhan as ZH
        self.ZH = ZH

    def test_local_and_offset(self):
        inst, _ = self.ZH.parse_moment("2026-12-03 21:40", "Asia/Shanghai")
        self.assertEqual(inst, datetime(2026, 12, 3, 13, 40, tzinfo=timezone.utc))
        inst, _ = self.ZH.parse_moment("2026-12-03 21:40:30+08:00", "America/New_York")   # 显式偏移优先
        self.assertEqual(inst, datetime(2026, 12, 3, 13, 40, 30, tzinfo=timezone.utc))
        inst, _ = self.ZH.parse_moment("2026-12-03T13:40Z", "Asia/Tokyo")
        self.assertEqual(inst, datetime(2026, 12, 3, 13, 40, tzinfo=timezone.utc))

    def test_dst_gap_and_overlap_fail_hard(self):
        with self.assertRaises(ValueError):
            self.ZH.parse_moment("2026-03-08 02:30", "America/New_York")      # 拨快空档
        with self.assertRaises(ValueError):
            self.ZH.parse_moment("2026-11-01 01:30", "America/New_York")      # 回拨重复
        with self.assertRaises(ValueError):
            self.ZH.parse_moment("明天下午", "Asia/Shanghai")

    def test_boundary_candidates(self):
        self.assertEqual(len(self.ZH.shichen_candidates(datetime(2026, 12, 3, 12, 0), "")), 1)   # 午时正中
        got = self.ZH.shichen_candidates(datetime(2026, 12, 3, 12, 57), "")
        self.assertEqual([BR.zhi_of(t) for t in got][:2], ["午", "未"])
        got = self.ZH.shichen_candidates(datetime(2026, 12, 3, 13, 3), "")
        self.assertEqual([BR.zhi_of(t) for t in got][:2], ["未", "午"])


@unittest.skipUnless(HAS_NODE, "node 不可用")
class TestZhanCast(unittest.TestCase):
    def setUp(self):
        import zhan as ZH
        self.ZH = ZH
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir)

    def _run(self, *argv):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return self.ZH.main(list(argv))

    def test_origin_palace_table(self):
        """来因宫 = 年干所在宫，不落子丑：甲戌 乙酉 丙申 丁未 戊午 己巳 庚辰 辛卯 壬寅 癸亥。"""
        want = dict(zip("甲乙丙丁戊己庚辛壬癸", ["戌", "酉", "申", "未", "午", "巳", "辰", "卯", "寅", "亥"]))
        for y in range(2020, 2030):
            c = self.ZH.scene_chart(datetime(y, 7, 1, 12, 0), "M")
            stem = c["ziwei"]["meta"]["chineseDate"][0]
            self.assertEqual(c["heaven"]["gz"], stem + want[stem], y)
            self.assertEqual(c["direction"], "顺" if "甲丙戊庚壬".find(stem) >= 0 else "逆", y)
            self.assertEqual(c["human"]["name"], "命宫")

    def test_cast_register_resolve_and_tamper(self):
        z = os.path.join(self.dir, "zhan")
        self.assertEqual(self._run("cast", "--question", "能成吗", "--gender", "F", "--place", "上海",
                                   "--at", "2026-12-03 21:40", "--dir", z), 0)
        rec = _load(os.path.join(z, "Z1.json"))
        self.assertEqual((rec["charts"][0]["shichen"], rec["charts"][0]["heaven"]["gz"]), ("亥", "丙申"))
        self.assertEqual([t["ganzhi"] for t in rec["charts"][0]["time_mutagens"]], ["丙午", "己亥", "辛亥", "己亥"])
        with self.assertRaises(SystemExit):
            self._run("resolve", "--dir", z, "--entry", "Q1", "--outcome", "hit", "--text", "x")   # 未封存
        with self.assertRaises(SystemExit):
            self._run("register", "--dir", z, "--cast", "Z1", "--predict", "能", "--check-by", "2026-12-01")
        self._run("register", "--dir", z, "--cast", "Z1", "--predict", "能", "--check-by", "2026-12-31")
        self._run("resolve", "--dir", z, "--entry", "Q1", "--outcome", "hit", "--text", "成了")
        with self.assertRaises(SystemExit):
            self._run("resolve", "--dir", z, "--entry", "Q1", "--outcome", "miss", "--text", "改口")
        t, overdue, problems = self.ZH.tally(z, _load(os.path.join(z, "ledger.json")))
        self.assertEqual((t["单论"]["hit"], problems, overdue), (1, [], []))
        rec["question"] = "改过的问题"
        with open(os.path.join(z, "Z1.json"), "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False)
        t, _o, problems = self.ZH.tally(z, _load(os.path.join(z, "ledger.json")))
        self.assertEqual(t, {})
        self.assertTrue(any("被改动" in p for p in problems))

    def test_cast_linked_to_case(self):
        import chart as C
        case = os.path.join(self.dir, "demo")
        with redirect_stdout(io.StringIO()):
            C.main(["natal", "--case", case, "--date", "1990-03-15", "--time", "14:30", "--uncertainty", "0",
                    "--gender", "M", "--place", "北京", "--as-of", "2026-12-03"])
        self._run("cast", "--question", "晋升能过吗", "--place", "北京", "--case", case, "--at", "2026-12-03 15:00")
        rec = _load(os.path.join(case, "zhan", "Z1.json"))
        self.assertEqual(rec["gender"], "M")                        # 命主本人发问：取命主性别
        n = rec["natal"]
        self.assertEqual(n["hypothesis"], "H1")
        self.assertEqual(n["bazi"]["liunian"]["ganzhi"], "丙午")
        self.assertEqual(n["bazi"]["liuyue"]["ganzhi"], "己亥")      # 大雪(12-07)前仍是亥月
        self.assertEqual(n["bazi"]["liuri"]["ganzhi"], "辛亥")
        self.assertEqual(n["ziwei"]["yearly"]["natalPalace"], "夫妻宫")
        self.assertTrue(n["vedic"]["dasha"]["md"])
        with open(os.path.join(case, "zhan", "Z1.md"), encoding="utf-8") as f:
            self.assertIn("命主此刻", f.read())


if __name__ == "__main__":
    unittest.main()
