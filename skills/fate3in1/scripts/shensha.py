# Part of Fate3in1. Copyright (C) 2026 Fate3in1 contributors.
# SPDX-License-Identifier: AGPL-3.0-only
# Origin: utils/shensha.py of the DAOBaZi/fate project (same author), relicensed here.
# -*- coding: utf-8 -*-
"""神煞计算（子平常用）——纯查表，无外部依赖。

compute_shensha(gans, zhis) 接收四柱天干、地支（顺序 [年, 月, 日, 时]），
按标准规则把 羊刃/禄神/驿马/桃花(咸池)/华盖/空亡(旬空)/天乙贵人 标到所在柱。

参照星定法（口径声明，便于复核）：
- 羊刃：以【日干】取阳刃（仅阳干有：甲卯 丙午 戊午 庚酉 壬子）。
- 禄神：以【日干】取建禄（甲寅 乙卯 丙戊巳 丁己午 庚申 辛酉 壬亥 癸子）。
- 天乙贵人：以【日干】取（甲戊庚→丑未 乙己→子申 丙丁→亥酉 壬癸→卯巳 辛→寅午）。
- 驿马/桃花/华盖：以【年支 与 日支】所属三合局取（取并集）。
- 空亡：以【日柱】所在旬取两空支。
"""

GAN = list("甲乙丙丁戊己庚辛壬癸")
ZHI = list("子丑寅卯辰巳午未申酉戌亥")

YANGREN = {'甲': '卯', '丙': '午', '戊': '午', '庚': '酉', '壬': '子'}  # 阳刃（阴干不立羊刃）
LU = {'甲': '寅', '乙': '卯', '丙': '巳', '丁': '午', '戊': '巳',
      '己': '午', '庚': '申', '辛': '酉', '壬': '亥', '癸': '子'}
TIANYI = {'甲': '丑未', '戊': '丑未', '庚': '丑未', '乙': '子申', '己': '子申',
          '丙': '亥酉', '丁': '亥酉', '壬': '卯巳', '癸': '卯巳', '辛': '寅午'}

_TRINES = ('申子辰', '寅午戌', '巳酉丑', '亥卯未')
YIMA = {'申子辰': '寅', '寅午戌': '申', '巳酉丑': '亥', '亥卯未': '巳'}       # 驿马
TAOHUA = {'申子辰': '酉', '寅午戌': '卯', '巳酉丑': '午', '亥卯未': '子'}     # 桃花(咸池)
HUAGAI = {'申子辰': '辰', '寅午戌': '戌', '巳酉丑': '丑', '亥卯未': '未'}     # 华盖


def _trine_of(zhi):
    for t in _TRINES:
        if zhi in t:
            return t
    return None


def xunkong(day_gan, day_zhi):
    """日柱所在旬的两个空亡地支。"""
    g, z = GAN.index(day_gan), ZHI.index(day_zhi)
    return [ZHI[(z - g + 10) % 12], ZHI[(z - g + 11) % 12]]


def compute_shensha(gans, zhis):
    """返回 dict：per_pillar(四柱各自神煞 list) + 各参照星支，便于渲染与复核。

    gans, zhis: 长度 4 的序列，顺序 [年, 月, 日, 时]。
    """
    assert len(gans) == 4 and len(zhis) == 4, "需要四柱天干、地支各 4 个"
    dg, dz = gans[2], zhis[2]                      # 日干、日支
    blade = YANGREN.get(dg)
    lu = LU.get(dg)
    tianyi = set(TIANYI.get(dg, ''))
    kong = xunkong(dg, dz)
    refs = [_trine_of(zhis[0]), _trine_of(dz)]     # 年支、日支 三合局
    yima = {YIMA[r] for r in refs if r}
    taohua = {TAOHUA[r] for r in refs if r}
    huagai = {HUAGAI[r] for r in refs if r}

    per = []
    for zhi in zhis:
        s = []
        if blade and zhi == blade:
            s.append('羊刃')
        if lu and zhi == lu:
            s.append('禄神')
        if zhi in tianyi:
            s.append('天乙贵人')
        if zhi in yima:
            s.append('驿马')
        if zhi in taohua:
            s.append('桃花')
        if zhi in huagai:
            s.append('华盖')
        if zhi in kong:
            s.append('空亡')
        per.append(s)

    return {
        'per_pillar': per,
        '空亡': kong, '羊刃支': blade, '禄支': lu,
        '天乙支': sorted(tianyi), '驿马支': sorted(yima),
        '桃花支': sorted(taohua), '华盖支': sorted(huagai),
    }


def shensha_by_pillar_str(gans, zhis):
    """便于嵌入文字盘：返回四柱各自的神煞串（无则'—'）。"""
    res = compute_shensha(gans, zhis)
    return ['、'.join(p) if p else '—' for p in res['per_pillar']]
