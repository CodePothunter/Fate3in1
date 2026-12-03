#!/usr/bin/env node
/*
 * ziwei_chart.js — 紫微斗数排盘适配器（iztro → 结构化 JSON）
 *
 * Part of Fate3in1. Copyright (C) 2026 Fate3in1 contributors.
 * SPDX-License-Identifier: AGPL-3.0-only
 * Charting is done by iztro (MIT, (c) 2023 All Contributors, https://github.com/SylarLong/iztro);
 * this file only adapts iztro's output into a stable JSON contract.
 *
 * 用法：node ziwei_chart.js '<json>'
 *   入参：{
 *     date: 'YYYY-M-D',          // 排盘用日期（已按真太阳时/晚子换日处理好的公历日期，或农历）
 *     cal: 'solar' | 'lunar',
 *     isLeap: false,             // 农历闰月
 *     timeIndex: 0..12,          // 0=早子 1=丑 … 11=亥 12=晚子
 *     gender: '男' | '女',
 *     yearDivide: 'normal'|'exact', horoscopeDivide: 'normal'|'exact', dayDivide: 'forward'|'current',
 *     years: [{year, date}],     // 运限采样：每年一个采样日（Python 侧给出）
 *     months: [{key, date}]      // 流月采样：每个农历月一个采样日（Python 侧给出）
 *   }
 *   出参：stdout 一行 JSON；出错写 stderr 并以退出码 1 结束（硬失败，绝不输出残缺盘）。
 */
'use strict';

const path = require('path');
let iztro;
try {
  iztro = require(path.join(__dirname, 'node_modules', 'iztro'));
} catch (e) {
  process.stderr.write('无法加载 iztro（请在 engine/ziwei 下执行 npm ci）：' + e.message + '\n');
  process.exit(1);
}
const { astro } = iztro;

// 十干四化（禄权科忌）。与 iztro 默认（全书派）一致，用于宫干飞化与自化计算。
const MUT = {
  甲: ['廉贞', '破军', '武曲', '太阳'], 乙: ['天机', '天梁', '紫微', '太阴'],
  丙: ['天同', '天机', '文昌', '廉贞'], 丁: ['太阴', '天同', '天机', '巨门'],
  戊: ['贪狼', '太阴', '右弼', '天机'], 己: ['武曲', '贪狼', '天梁', '文曲'],
  庚: ['太阳', '武曲', '太阴', '天同'], 辛: ['巨门', '太阳', '文曲', '文昌'],
  壬: ['天梁', '紫微', '左辅', '武曲'], 癸: ['破军', '巨门', '太阴', '贪狼'],
};
const MK = ['禄', '权', '科', '忌'];
const arr = (v) => (Array.isArray(v) ? v : []);
const label = (n) => (n ? (n.endsWith('宫') ? n : n + '宫') : '');

function fail(msg) {
  process.stderr.write(msg + '\n');
  process.exit(1);
}

function main() {
  let cfg;
  try { cfg = JSON.parse(process.argv[2] || '{}'); } catch (e) { fail('入参 JSON 解析失败：' + e.message); }
  if (!cfg.date) fail('缺少 date');
  const ti = Number.isInteger(cfg.timeIndex) ? cfg.timeIndex : parseInt(cfg.timeIndex, 10);
  if (!(ti >= 0 && ti <= 12)) fail('timeIndex 必须是 0..12：' + cfg.timeIndex);
  const gender = cfg.gender === '女' ? '女' : (cfg.gender === '男' ? '男' : null);
  if (!gender) fail('gender 必须是 男/女');

  const conf = {
    yearDivide: cfg.yearDivide || 'normal',
    horoscopeDivide: cfg.horoscopeDivide || 'normal',
    dayDivide: cfg.dayDivide || 'forward',
    algorithm: cfg.algorithm || 'default',
  };
  astro.config(conf);

  let a;
  try {
    a = cfg.cal === 'lunar'
      ? astro.byLunar(cfg.date, ti, gender, !!cfg.isLeap, true, 'zh-CN')
      : astro.bySolar(cfg.date, ti, gender, true, 'zh-CN');
  } catch (e) { fail('排盘失败：' + e.message); }

  const palaces = a.palaces;
  const starHome = {};             // 星名 → 宫 index
  palaces.forEach((p) => arr(p.majorStars).concat(arr(p.minorStars)).forEach((s) => { starHome[s.name] = p.index; }));
  const nameAt = (i) => (palaces[i] ? label(palaces[i].name) : '');
  const where = (star) => (star in starHome ? nameAt(starHome[star]) : '不入盘');
  const mutList = (stars) => arr(stars).map((s, i) => ({ mutagen: MK[i], star: s, palace: where(s) }));

  function starObj(s, p) {
    const o = { name: s.name, brightness: s.brightness || '', birthMutagen: s.mutagen || '' };
    const own = MUT[p.heavenlyStem] || [];
    const k = own.indexOf(s.name);
    if (k >= 0) o.selfOut = MK[k];                 // 离心自化：本宫宫干化本宫星
    const opp = palaces[(p.index + 6) % 12];
    const k2 = (MUT[opp.heavenlyStem] || []).indexOf(s.name);
    if (k2 >= 0) o.selfIn = MK[k2];                // 向心自化：对宫宫干化入本宫星
    return o;
  }

  const outPalaces = palaces.map((p) => ({
    index: p.index,
    name: label(p.name),
    stem: p.heavenlyStem,
    branch: p.earthlyBranch,
    isBody: !!p.isBodyPalace,
    isOrigin: !!p.isOriginalPalace,      // 来因宫
    major: arr(p.majorStars).map((s) => starObj(s, p)),
    minor: arr(p.minorStars).map((s) => starObj(s, p)),
    adjective: arr(p.adjectiveStars).map((s) => s.name),
    changsheng12: p.changsheng12, boshi12: p.boshi12, jiangqian12: p.jiangqian12, suiqian12: p.suiqian12,
    decadal: { range: p.decadal.range, stem: p.decadal.heavenlyStem, branch: p.decadal.earthlyBranch },
    ages: arr(p.ages).slice(0, 8),        // 小限虚岁
    fly: mutList(MUT[p.heavenlyStem] || []),  // 宫干四化飞入何宫
    surround: [(p.index + 4) % 12, (p.index + 6) % 12, (p.index + 8) % 12].map(nameAt), // 三合两宫 + 对宫
  }));

  const years = arr(cfg.years).map((y) => {
    let h;
    try { h = a.horoscope(y.date); } catch (e) { fail('运限计算失败 ' + y.date + '：' + e.message); }
    const flow = {};
    arr(h.yearly.stars).forEach((g, k) => arr(g).forEach((s) => { (flow[nameAt(k)] = flow[nameAt(k)] || []).push(s.name); }));
    const decFlow = {};
    arr(h.decadal.stars).forEach((g, k) => arr(g).forEach((s) => { (decFlow[nameAt(k)] = decFlow[nameAt(k)] || []).push(s.name); }));
    const decPalace = palaces[h.decadal.index];
    // 叠宫：运限十二宫各落本命哪一宫（palaceNames[k] = 本命 index k 上的运限宫名）
    const overlay = (item) => arr(item.palaceNames).map((n, k) => ({ flow: label(n), natal: nameAt(k), index: k }));
    return {
      year: y.year,
      date: y.date,
      nominalAge: h.age.nominalAge,
      decadal: {
        index: h.decadal.index, natalPalace: nameAt(h.decadal.index),
        stem: h.decadal.heavenlyStem, branch: h.decadal.earthlyBranch,
        range: decPalace ? decPalace.decadal.range : null,
        mutagen: mutList(h.decadal.mutagen), flowStars: decFlow, overlay: overlay(h.decadal),
      },
      smallLimit: { index: h.age.index, natalPalace: nameAt(h.age.index) },
      yearly: {
        index: h.yearly.index, natalPalace: nameAt(h.yearly.index),
        stem: h.yearly.heavenlyStem, branch: h.yearly.earthlyBranch,
        mutagen: mutList(h.yearly.mutagen), flowStars: flow, overlay: overlay(h.yearly),
      },
    };
  });

  const months = arr(cfg.months).map((m) => {
    let h;
    try { h = a.horoscope(m.date); } catch (e) { fail('流月计算失败 ' + m.date + '：' + e.message); }
    return {
      key: m.key, date: m.date,
      lunarDate: h.lunarDate,
      monthly: {
        index: h.monthly.index, natalPalace: nameAt(h.monthly.index),
        stem: h.monthly.heavenlyStem, branch: h.monthly.earthlyBranch,
        mutagen: mutList(h.monthly.mutagen),
      },
      yearly: { index: h.yearly.index, natalPalace: nameAt(h.yearly.index), stem: h.yearly.heavenlyStem, branch: h.yearly.earthlyBranch },
    };
  });

  const out = {
    engine: { name: 'iztro', version: iztro.version || 'unknown', config: conf },
    meta: {
      gender: a.gender, solarDate: a.solarDate, lunarDate: a.lunarDate, chineseDate: a.chineseDate,
      time: a.time, timeRange: a.timeRange, fiveElementsClass: a.fiveElementsClass,
      soul: a.soul, body: a.body,
      soulBranch: a.earthlyBranchOfSoulPalace, bodyBranch: a.earthlyBranchOfBodyPalace,
      zodiac: a.zodiac, sign: a.sign,
      birthMutagen: mutList(MUT[a.chineseDate.split(' ')[0][0]] || []),
    },
    palaces: outPalaces,
    years,
    months,
  };
  process.stdout.write(JSON.stringify(out) + '\n');
}

main();
