# -*- coding: utf-8 -*-
# Part of Fate3in1. Copyright (C) 2026 Fate3in1 contributors.
# SPDX-License-Identifier: AGPL-3.0-only
"""出生时刻规整 + 起盘假设（hypotheses）生成。

三套盘对「时间」的依赖不同，必须分开处理：

  八字  年/月柱：按节气瞬间（lunar_python 节气表为北京时间 UTC+8）→ 用 UTC+8 表示的瞬间
        日/时柱：按出生地真太阳时（默认，可 --zhi-basis clock 改用钟表时）
  紫微  按出生地真太阳时的农历日期 + 时辰（与八字日/时柱同一口径）
  吠陀  只认物理瞬间（UTC）+ 经纬度；上升星座约每 2 小时换一个星座

不确定性来源（每一种都可能把同一个人排成不同的盘）：
  1. 钟点精度（±N 分钟）跨越了时辰边界或上升星座边界
  2. 真太阳时 与 钟表时 落在不同时辰（流派差异）
  3. 夏令时：登记时间到底是夏令时钟点还是标准时钟点（中国 1986–1991 等）
  4. 晚子时（23:00–24:00）日柱换不换日（流派差异）

本模块把这些全部展开成离散的「起盘假设」，交给对轨流程用命主的真实经历去裁决，
而不是凭叙事挑一套顺眼的盘。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict
from datetime import date, datetime, timedelta, timezone
from typing import List, Optional

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

ZHI = "子丑寅卯辰巳午未申酉戌亥"
CN_TZ = timezone(timedelta(hours=8))

# 常用出生地（纬度, 经度, IANA 时区）。精确起盘请直接给 --lat/--lon/--tz。
PLACES = {
    "北京": (39.9042, 116.4074, "Asia/Shanghai"), "天津": (39.3434, 117.3616, "Asia/Shanghai"),
    "上海": (31.2304, 121.4737, "Asia/Shanghai"), "重庆": (29.5630, 106.5516, "Asia/Shanghai"),
    "石家庄": (38.0428, 114.5149, "Asia/Shanghai"), "太原": (37.8706, 112.5489, "Asia/Shanghai"),
    "呼和浩特": (40.8414, 111.7519, "Asia/Shanghai"), "沈阳": (41.8057, 123.4315, "Asia/Shanghai"),
    "大连": (38.9140, 121.6147, "Asia/Shanghai"), "长春": (43.8171, 125.3235, "Asia/Shanghai"),
    "哈尔滨": (45.8038, 126.5350, "Asia/Shanghai"), "南京": (32.0603, 118.7969, "Asia/Shanghai"),
    "苏州": (31.2989, 120.5853, "Asia/Shanghai"), "杭州": (30.2741, 120.1551, "Asia/Shanghai"),
    "宁波": (29.8683, 121.5440, "Asia/Shanghai"), "合肥": (31.8206, 117.2272, "Asia/Shanghai"),
    "福州": (26.0745, 119.2965, "Asia/Shanghai"), "厦门": (24.4798, 118.0894, "Asia/Shanghai"),
    "南昌": (28.6829, 115.8579, "Asia/Shanghai"), "济南": (36.6512, 117.1201, "Asia/Shanghai"),
    "青岛": (36.0671, 120.3826, "Asia/Shanghai"), "郑州": (34.7466, 113.6253, "Asia/Shanghai"),
    "武汉": (30.5928, 114.3055, "Asia/Shanghai"), "长沙": (28.2282, 112.9388, "Asia/Shanghai"),
    "广州": (23.1291, 113.2644, "Asia/Shanghai"), "深圳": (22.5431, 114.0579, "Asia/Shanghai"),
    "汕头": (23.3535, 116.6820, "Asia/Shanghai"), "南宁": (22.8170, 108.3665, "Asia/Shanghai"),
    "海口": (20.0440, 110.1999, "Asia/Shanghai"), "成都": (30.5728, 104.0668, "Asia/Shanghai"),
    "贵阳": (26.6470, 106.6302, "Asia/Shanghai"), "昆明": (24.8801, 102.8329, "Asia/Shanghai"),
    "拉萨": (29.6525, 91.1721, "Asia/Shanghai"), "西安": (34.3416, 108.9398, "Asia/Shanghai"),
    "兰州": (36.0611, 103.8343, "Asia/Shanghai"), "西宁": (36.6171, 101.7782, "Asia/Shanghai"),
    "银川": (38.4872, 106.2309, "Asia/Shanghai"), "乌鲁木齐": (43.8256, 87.6168, "Asia/Shanghai"),
    "香港": (22.3193, 114.1694, "Asia/Hong_Kong"), "澳门": (22.1987, 113.5439, "Asia/Macau"),
    "台北": (25.0330, 121.5654, "Asia/Taipei"), "高雄": (22.6273, 120.3014, "Asia/Taipei"),
    "新加坡": (1.3521, 103.8198, "Asia/Singapore"), "吉隆坡": (3.1390, 101.6869, "Asia/Kuala_Lumpur"),
    "东京": (35.6762, 139.6503, "Asia/Tokyo"), "首尔": (37.5665, 126.9780, "Asia/Seoul"),
    "曼谷": (13.7563, 100.5018, "Asia/Bangkok"), "悉尼": (-33.8688, 151.2093, "Australia/Sydney"),
    "伦敦": (51.5074, -0.1278, "Europe/London"), "巴黎": (48.8566, 2.3522, "Europe/Paris"),
    "纽约": (40.7128, -74.0060, "America/New_York"), "洛杉矶": (34.0522, -118.2437, "America/Los_Angeles"),
    "旧金山": (37.7749, -122.4194, "America/Los_Angeles"), "温哥华": (49.2827, -123.1207, "America/Vancouver"),
    "多伦多": (43.6532, -79.3832, "America/Toronto"), "新德里": (28.6139, 77.2090, "Asia/Kolkata"),
    # 地级市（坐标精度约 0.05°，对真太阳时的影响小于 1 分钟）
    "无锡": (31.49, 120.31, "Asia/Shanghai"), "常州": (31.81, 119.97, "Asia/Shanghai"),
    "南通": (31.98, 120.89, "Asia/Shanghai"), "徐州": (34.26, 117.18, "Asia/Shanghai"),
    "扬州": (32.39, 119.41, "Asia/Shanghai"), "温州": (28.00, 120.70, "Asia/Shanghai"),
    "绍兴": (30.00, 120.58, "Asia/Shanghai"), "嘉兴": (30.75, 120.76, "Asia/Shanghai"),
    "金华": (29.08, 119.65, "Asia/Shanghai"), "台州": (28.66, 121.42, "Asia/Shanghai"),
    "佛山": (23.02, 113.12, "Asia/Shanghai"), "东莞": (23.02, 113.75, "Asia/Shanghai"),
    "珠海": (22.27, 113.58, "Asia/Shanghai"), "中山": (22.52, 113.39, "Asia/Shanghai"),
    "惠州": (23.11, 114.42, "Asia/Shanghai"), "江门": (22.58, 113.08, "Asia/Shanghai"),
    "湛江": (21.27, 110.36, "Asia/Shanghai"), "茂名": (21.66, 110.93, "Asia/Shanghai"),
    "揭阳": (23.55, 116.37, "Asia/Shanghai"), "潮州": (23.66, 116.62, "Asia/Shanghai"),
    "梅州": (24.29, 116.12, "Asia/Shanghai"), "泉州": (24.87, 118.68, "Asia/Shanghai"),
    "漳州": (24.51, 117.65, "Asia/Shanghai"), "莆田": (25.45, 119.01, "Asia/Shanghai"),
    "洛阳": (34.62, 112.45, "Asia/Shanghai"), "开封": (34.80, 114.31, "Asia/Shanghai"),
    "南阳": (33.00, 112.53, "Asia/Shanghai"), "唐山": (39.63, 118.18, "Asia/Shanghai"),
    "保定": (38.87, 115.46, "Asia/Shanghai"), "邯郸": (36.61, 114.49, "Asia/Shanghai"),
    "大同": (40.08, 113.30, "Asia/Shanghai"), "包头": (40.66, 109.84, "Asia/Shanghai"),
    "鞍山": (41.11, 122.99, "Asia/Shanghai"), "吉林市": (43.84, 126.55, "Asia/Shanghai"),
    "大庆": (46.59, 125.10, "Asia/Shanghai"), "烟台": (37.46, 121.45, "Asia/Shanghai"),
    "潍坊": (36.71, 119.16, "Asia/Shanghai"), "临沂": (35.10, 118.36, "Asia/Shanghai"),
    "淄博": (36.81, 118.05, "Asia/Shanghai"), "济宁": (35.41, 116.59, "Asia/Shanghai"),
    "宜昌": (30.69, 111.29, "Asia/Shanghai"), "襄阳": (32.01, 112.12, "Asia/Shanghai"),
    "岳阳": (29.36, 113.13, "Asia/Shanghai"), "衡阳": (26.89, 112.57, "Asia/Shanghai"),
    "株洲": (27.83, 113.13, "Asia/Shanghai"), "桂林": (25.27, 110.29, "Asia/Shanghai"),
    "柳州": (24.33, 109.41, "Asia/Shanghai"), "三亚": (18.25, 109.51, "Asia/Shanghai"),
    "绵阳": (31.47, 104.68, "Asia/Shanghai"), "遵义": (27.73, 106.93, "Asia/Shanghai"),
    "大理": (25.61, 100.27, "Asia/Shanghai"), "丽江": (26.87, 100.23, "Asia/Shanghai"),
    "咸阳": (34.33, 108.71, "Asia/Shanghai"), "宝鸡": (34.36, 107.24, "Asia/Shanghai"),
    "延安": (36.59, 109.49, "Asia/Shanghai"), "喀什": (39.47, 75.99, "Asia/Shanghai"),
    "芜湖": (31.33, 118.43, "Asia/Shanghai"), "赣州": (25.83, 114.93, "Asia/Shanghai"),
    "九江": (29.71, 116.00, "Asia/Shanghai"), "台中": (24.15, 120.67, "Asia/Taipei"),
    "台南": (22.99, 120.21, "Asia/Taipei"), "新竹": (24.80, 120.97, "Asia/Taipei"),
    "槟城": (5.41, 100.33, "Asia/Kuala_Lumpur"), "新山": (1.49, 103.74, "Asia/Kuala_Lumpur"),
    "大阪": (34.69, 135.50, "Asia/Tokyo"), "墨尔本": (-37.81, 144.96, "Australia/Melbourne"),
    "奥克兰": (-36.85, 174.76, "Pacific/Auckland"), "芝加哥": (41.88, -87.63, "America/Chicago"),
    "西雅图": (47.61, -122.33, "America/Los_Angeles"), "波士顿": (42.36, -71.06, "America/New_York"),
    "柏林": (52.52, 13.40, "Europe/Berlin"), "莫斯科": (55.76, 37.62, "Europe/Moscow"),
    "迪拜": (25.20, 55.27, "Asia/Dubai"), "孟买": (19.08, 72.88, "Asia/Kolkata"),
    "雅加达": (-6.21, 106.85, "Asia/Jakarta"), "马尼拉": (14.60, 120.98, "Asia/Manila"),
    "胡志明市": (10.82, 106.63, "Asia/Ho_Chi_Minh"),
}

# 只写到省/国家时回退到省会/首都（会在可信度里注明精度有限）
REGION_CAPITAL = {
    "河北": "石家庄", "山西": "太原", "内蒙古": "呼和浩特", "辽宁": "沈阳", "吉林省": "长春", "黑龙江": "哈尔滨",
    "江苏": "南京", "浙江": "杭州", "安徽": "合肥", "福建": "福州", "江西": "南昌", "山东": "济南",
    "河南": "郑州", "湖北": "武汉", "湖南": "长沙", "广东": "广州", "广西": "南宁", "海南": "海口",
    "四川": "成都", "贵州": "贵阳", "云南": "昆明", "西藏": "拉萨", "陕西": "西安", "甘肃": "兰州",
    "青海": "西宁", "宁夏": "银川", "新疆": "乌鲁木齐", "台湾": "台北", "马来西亚": "吉隆坡",
    "日本": "东京", "韩国": "首尔", "泰国": "曼谷", "印度": "新德里", "英国": "伦敦", "法国": "巴黎",
    "德国": "柏林", "俄罗斯": "莫斯科", "菲律宾": "马尼拉", "越南": "胡志明市", "印尼": "雅加达",
}
_TRAD = str.maketrans("廣東臺灣門馬來亞蘇漢慶陽寧長濟鄭貴蘭烏齊魯雲廈銀華爾濱錫莊連瀋鄉縣區島灣溫紹嘉興鞍慶遼龍", 
                      "广东台湾门马来亚苏汉庆阳宁长济郑贵兰乌齐鲁云厦银华尔滨锡庄连沈乡县区岛湾温绍嘉兴鞍庆辽龙")


@dataclass
class Place:
    name: str
    lat: float
    lon: float
    tz: str
    source: str  # 'explicit' | 'table' | 'timezonefinder'


def resolve_place(name: str = "", lat: Optional[float] = None, lon: Optional[float] = None,
                  tz: Optional[str] = None, geocode: bool = False) -> Place:
    """经纬度优先 → 内置城市表 → 省/国家回退到省会 → （经用户同意）联网地理编码。
    全都不行就硬失败——绝不默认东经 120°。"""
    if lat is not None and lon is not None:
        if not tz:
            try:
                from timezonefinder import TimezoneFinder
                tz = TimezoneFinder().timezone_at(lat=lat, lng=lon)
            except Exception:
                tz = None
            if not tz:
                raise ValueError("给了经纬度但无法推出时区，请加 --tz（IANA 名，如 Asia/Shanghai）")
            return Place(name or "%.4f,%.4f" % (lat, lon), float(lat), float(lon), tz, "timezonefinder")
        return Place(name or "%.4f,%.4f" % (lat, lon), float(lat), float(lon), tz, "explicit")
    if name:
        key = name.strip().translate(_TRAD)
        if key in PLACES:
            a, o, z = PLACES[key]
            return Place(name, a, o, tz or z, "table:" + key)
        hits = [k for k in PLACES if k in key or (len(key) >= 2 and key in k)]
        if len(hits) > 1:   # 「广东广州」同时命中多个时取最长（最具体）的那个
            longest = max(hits, key=len)
            if all(h in longest or h in key for h in hits) and sum(1 for h in hits if len(h) == len(longest)) == 1:
                hits = [longest]
        if len(hits) == 1:
            a, o, z = PLACES[hits[0]]
            return Place(name, a, o, tz or z, "table:" + hits[0])
        if len(hits) > 1:
            raise ValueError("地名「%s」有歧义（%s），请写全或给经纬度" % (name, "、".join(hits)))
        region = [r for r in REGION_CAPITAL if r in key]
        if region:
            cap = REGION_CAPITAL[max(region, key=len)]
            a, o, z = PLACES[cap]
            return Place(name, a, o, tz or z, "region:%s→%s（只到省/国家，按省会/首都，精度有限）" % (max(region, key=len), cap))
        if geocode:
            return _geocode(name, tz)
    raise ValueError("找不到出生地「%s」。可以：①写到城市（如「广东佛山」）；②给经纬度 --lat --lon；"
                     "③经用户同意后加 --geocode 联网查询（地名会发送给 OpenStreetMap）。" % name)


def _geocode(name: str, tz: Optional[str]) -> Place:
    import os
    from geopy.geocoders import Nominatim
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or os.environ.get("ALL_PROXY")
    geo = Nominatim(user_agent="fate3in1-skill", timeout=10, proxies={"https": proxy, "http": proxy} if proxy else None)
    loc = geo.geocode(name)
    if not loc:
        raise ValueError("联网也查不到「%s」，请换个写法或直接给经纬度" % name)
    if not tz:
        from timezonefinder import TimezoneFinder
        tz = TimezoneFinder().timezone_at(lat=loc.latitude, lng=loc.longitude)
    return Place(name, float(loc.latitude), float(loc.longitude), tz, "geocode:OpenStreetMap（%s）" % loc.address[:40])


# ───────────────────────────── 真太阳时 ─────────────────────────────

def equation_of_time_minutes(dt_utc: datetime) -> float:
    """NOAA 近似，视太阳时 − 平太阳时（分钟），精度约 ±0.5 分钟。"""
    doy = dt_utc.timetuple().tm_yday
    leap = dt_utc.year % 4 == 0 and (dt_utc.year % 100 != 0 or dt_utc.year % 400 == 0)
    gamma = 2 * math.pi / (366 if leap else 365) * (doy - 1 + (dt_utc.hour - 12) / 24.0)
    return 229.18 * (0.000075 + 0.001868 * math.cos(gamma) - 0.032077 * math.sin(gamma)
                     - 0.014615 * math.cos(2 * gamma) - 0.040849 * math.sin(2 * gamma))


def true_solar_time(dt_utc: datetime, lon: float) -> datetime:
    """出生地视太阳时（naive datetime）。"""
    offset = lon * 4.0 + equation_of_time_minutes(dt_utc)
    return (dt_utc + timedelta(minutes=offset)).replace(tzinfo=None)


def month_pillar(bj_time: datetime) -> str:
    """节气月柱（年柱+月柱）。lunar_python 节气表为北京时间，故传 UTC+8 表示的时刻。"""
    from lunar_python import Solar
    ec = Solar.fromYmdHms(bj_time.year, bj_time.month, bj_time.day,
                          bj_time.hour, bj_time.minute, bj_time.second).getLunar().getEightChar()
    return ec.getYear() + ec.getMonth()


def zhi_of(dt: datetime) -> str:
    return ZHI[((dt.hour + 1) // 2) % 12]


def ziwei_time_index(dt: datetime) -> int:
    """iztro timeIndex：0=早子(00–01) 1=丑 … 11=亥 12=晚子(23–24)。"""
    if dt.hour == 23:
        return 12
    return (dt.hour + 1) // 2


def minutes_to_zhi_boundary(dt: datetime) -> float:
    """距最近时辰边界（奇数整点）的分钟数。"""
    m = dt.hour * 60 + dt.minute + dt.second / 60.0
    pos = (m - 60) % 120
    return min(pos, 120 - pos)


# ───────────────────────────── 起盘假设 ─────────────────────────────

@dataclass
class Hypothesis:
    id: str
    instant_utc: datetime            # 物理瞬间
    local_civil: datetime            # 出生地 IANA 时区下的墙上时间（供吠陀引擎）
    local_fold: int
    bj_time: datetime                # UTC+8 表示（八字年/月柱、节气比较用）
    zhi_time: datetime               # 八字日/时柱 + 紫微所用时间（真太阳时或钟表时）
    zhi_basis: str                   # 'tst' | 'clock'
    zi_rule: str                     # 'late_zi_next_day' | 'late_zi_same_day'
    dst_reading: str                 # 'as_recorded' | 'recorded_was_standard' | 'no_dst'
    recorded_clock: Optional[datetime] = None  # 命主登记的钟点（窗口内的采样值）
    window: tuple = ("", "")         # 该假设在钟点窗口内覆盖的钟点区间
    lagna: str = ""                  # 吠陀上升星座（由 vedic 模块填）
    fingerprint: str = ""            # 由 chart.fingerprint 填，与编号无关
    d9_range: List[str] = field(default_factory=list)  # 合并样本中出现过的 D9 上升
    notes: List[str] = field(default_factory=list)

    @property
    def zhi(self) -> str:
        return zhi_of(self.zhi_time)

    def key(self):
        return (self.zhi_time.date().isoformat(), self.zhi, self.zi_rule if self.zhi_time.hour == 23 else "",
                self.lagna, month_pillar(self.bj_time))

    def to_dict(self):
        d = asdict(self)
        d["zhi"] = self.zhi
        return d


@dataclass
class BirthInput:
    y: int
    m: int
    d: int
    hour: Optional[int]
    minute: int
    gender: str                      # 'M' | 'F'
    place: Place
    uncertainty_min: int = 10        # 钟点精度 ±N 分钟
    zhi_only: Optional[str] = None   # 只知道时辰（如 '午'）
    zhi_basis: str = "tst"           # 默认真太阳时
    dst: str = "ask"                 # 'ask' | 'on' | 'off'
    zi_rule: str = "late_zi_next_day"


def _localize(naive: datetime, tz: str, fold: int = 0) -> datetime:
    return naive.replace(tzinfo=ZoneInfo(tz), fold=fold)


def _std_offset(dt_local: datetime) -> timedelta:
    dst = dt_local.dst() or timedelta(0)
    return dt_local.utcoffset() - dst


def clock_window(b: BirthInput):
    """返回钟点窗口 [start, end]（naive 本地墙上时间）。

    只知时辰时：窗口 = 该时辰的钟表时区间（用于展开吠陀上升），八字/紫微直接用所报时辰。
    「子」在同一日期上有两段（00–01 早子、23–24 晚子），必须写明 早子/晚子。
    """
    if b.zhi_only:
        if b.zhi_only == "早子":
            start = datetime(b.y, b.m, b.d, 0, 0)
            return start, start + timedelta(minutes=59)
        if b.zhi_only == "晚子":
            start = datetime(b.y, b.m, b.d, 23, 0)
            return start, start + timedelta(minutes=59)
        if b.zhi_only == "子" or b.zhi_only not in ZHI:
            raise ValueError("--zhi 取 丑…亥 的单字，或 早子（00–01 点）/ 晚子（23–24 点）：%s" % b.zhi_only)
        idx = ZHI.index(b.zhi_only)
        start = datetime(b.y, b.m, b.d, (idx * 2 - 1) % 24, 0)
        return start, start + timedelta(minutes=119)
    if b.hour is None:
        raise ValueError("缺少出生钟点：请给 --time HH:MM、--zhi 时辰，或走生时校正流程")
    c = datetime(b.y, b.m, b.d, b.hour, b.minute)
    u = timedelta(minutes=max(0, int(b.uncertainty_min)))
    return c - u, c + u


def _dst_readings(b: BirthInput, sample_local: datetime):
    """该钟点若落在夏令时期间，展开两种读法；落在「拨快空档」（本地不存在的钟点）则只能是标准时。"""
    aware = _localize(sample_local, b.place.tz)
    roundtrip = aware.astimezone(timezone.utc).astimezone(ZoneInfo(b.place.tz)).replace(tzinfo=None)
    if roundtrip != sample_local:
        # 例：上海 1990-04-15 02:30——当天 02:00 直接拨到 03:00，登记的只能是标准时
        before = _localize(sample_local - timedelta(hours=3), b.place.tz)
        return [("nonexistent_as_standard", sample_local.replace(tzinfo=timezone(before.utcoffset())))]
    in_dst = bool(aware.dst())
    if not in_dst or b.dst == "on":
        return [("as_recorded" if in_dst else "no_dst", aware)]
    std = _std_offset(aware)
    as_standard = sample_local.replace(tzinfo=timezone(std))  # 登记时间其实是标准时
    if b.dst == "off":
        return [("recorded_was_standard", as_standard)]
    return [("as_recorded", aware), ("recorded_was_standard", as_standard)]


def build_hypotheses(b: BirthInput, lagna_fn=None, step_min: int = 2) -> List[Hypothesis]:
    """展开钟点窗口 × 夏令时读法 × 时辰口径 × 晚子规则，按盘面差异去重。

    lagna_fn(instant_utc) -> 星座名；不传则不按上升星座区分（纯八字/紫微场景）。
    """
    start, end = clock_window(b)
    # 命主直接报了时辰名：八字/紫微就用这个时辰（按钟表时口径），不再做真太阳时换算
    bases = ["clock"] if b.zhi_only else (["tst", "clock"] if b.zhi_basis == "both" else [b.zhi_basis])
    out, seen = [], {}
    t = start
    while t <= end:
        for dst_reading, aware in _dst_readings(b, t):
            inst = aware.astimezone(timezone.utc)
            loc = inst.astimezone(ZoneInfo(b.place.tz))
            for basis in bases:
                if basis == "tst":
                    zt = true_solar_time(inst, b.place.lon)
                else:   # 钟表时口径＝标准时钟点：夏令时读法下要先拨回一小时
                    zt = t - ((aware.dst() or timedelta(0)) if dst_reading == "as_recorded" else timedelta(0))
                rules = [b.zi_rule]
                if zt.hour == 23 and b.zi_rule == "both":
                    rules = ["late_zi_next_day", "late_zi_same_day"]
                elif b.zi_rule == "both":
                    rules = ["late_zi_next_day"]
                for rule in rules:
                    h = Hypothesis(id="", instant_utc=inst, local_civil=loc.replace(tzinfo=None),
                                   local_fold=loc.fold, bj_time=inst.astimezone(CN_TZ).replace(tzinfo=None),
                                   zhi_time=zt, zhi_basis=basis, zi_rule=rule, dst_reading=dst_reading,
                                   recorded_clock=t)
                    d9 = ""
                    if lagna_fn is not None:
                        lg = lagna_fn(inst)
                        h.lagna, d9 = (lg if isinstance(lg, tuple) else (lg, ""))
                    k = h.key() + (dst_reading,)
                    if k in seen:
                        seen[k].window = (seen[k].window[0], t.strftime("%H:%M"))
                        seen[k]._samples.append(h)
                        seen[k]._d9.append(d9)
                        continue
                    h.window = (t.strftime("%H:%M"), t.strftime("%H:%M"))
                    h._samples = [h]
                    h._d9 = [d9]
                    seen[k] = h
                    out.append(h)
        t += timedelta(minutes=step_min)
    # 每个假设取其覆盖区间的中点样本作代表时刻
    reps = []
    for i, h in enumerate(out, 1):
        s = h._samples
        rep = s[len(s) // 2]
        rep.id = "H%d" % i
        rep.window = h.window
        rep.notes = _notes_for(rep, b)
        d9s = list(dict.fromkeys(x for x in h._d9 if x))
        if len(d9s) > 1:
            rep.notes.append("窗口内 D9 上升在 %s 间变化（约每 13 分钟换座）：D9 相关结论降置信" % "/".join(d9s))
        rep.d9_range = d9s
        reps.append(rep)
    return reps


def _notes_for(h: Hypothesis, b: BirthInput) -> List[str]:
    notes = []
    if h.zhi_basis == "tst":
        d = int(round((h.zhi_time - h.recorded_clock).total_seconds() / 60.0))
        notes.append("真太阳时 %s（较登记钟点 %+d 分钟）" % (h.zhi_time.strftime("%Y-%m-%d %H:%M"), d))
    elif b.zhi_only:
        notes.append("命主所报时辰「%s」直接用于八字/紫微；钟点窗口仅用于展开吠陀上升" % b.zhi_only)
    else:
        notes.append("按登记钟表时定时辰（流派口径，不做真太阳时修正）")
    if minutes_to_zhi_boundary(h.zhi_time) < 15:
        notes.append("距时辰边界不足 15 分钟")
    if h.dst_reading == "as_recorded":
        notes.append("按登记钟点为夏令时解读")
    elif h.dst_reading == "recorded_was_standard":
        notes.append("按登记钟点实为标准时解读（夏令时期间）")
    elif h.dst_reading == "nonexistent_as_standard":
        notes.append("⚠️ 登记钟点落在夏令时拨快的空档内（当地不存在该钟点），只能按标准时解读——请核对出生证明")
    if h.zhi_time.hour == 23:
        notes.append("晚子时：%s" % ("日柱换次日（iztro dayDivide=forward）" if h.zi_rule == "late_zi_next_day"
                                     else "日柱不换日（dayDivide=current）"))
    return notes
