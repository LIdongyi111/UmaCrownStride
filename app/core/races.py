"""赛程表：某一天有哪些比赛（等级 / 场地 / 距离 / 距离类别 / 竞马场）。

数据来源：**抄 MaaUma** 的 `backend/data/parent_library/race_catalog.json`
（401 场，字段：grade / surface / distance_m / distance_category / career_time{year_index,month,half} / venue）。
已原样拷到 `data/races/race_catalog.json`，这里只做「按日期查」和「资质换算」。

日期键：游戏中「新手級 10月後半」= (year_index=1, month=10, half="second")；
year_index 1/2/3 = 新手級 / 經典級 / 資深級。

资质对应（和 `app/core/aptitude.py` 的键一致）：
    surface: turf→草地、dirt→沙地
    distance_category: sprint→短距離、mile→一哩、medium→中距離、long→長距離
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(r"F:\UmaAuto")
CATALOG = ROOT / "data" / "races" / "race_catalog.json"

SURFACE_CN = {"turf": "草地", "dirt": "沙地"}
DIST_CN = {"sprint": "短距離", "mile": "一哩", "medium": "中距離", "long": "長距離"}
STAGE_CN = {1: "新手級", 2: "經典級", 3: "資深級"}
GRADE_RANK = {"G1": 0, "G2": 1, "G3": 2, "OP": 3}

_catalog: list[dict] | None = None


def load() -> list[dict]:
    global _catalog
    if _catalog is None:
        payload = json.loads(CATALOG.read_text(encoding="utf-8"))
        _catalog = payload["races"]
    return _catalog


def parse_date(text: str | None) -> dict | None:
    """「新手級 10月後半」→ {"year_index":1,"month":10,"half":"second"}。

    兼容 OCR 掉字/加杂字（实测出现过「典級1月後半」「〔資深級9月前半」）。
    """
    if not text:
        return None
    year = None
    for idx, cn in STAGE_CN.items():
        if cn in text or cn[1:] in text:      # 「新手級」掉了「新」也能认出来
            year = idx
            break
    m = re.search(r"(\d{1,2})\s*月", text)
    if year is None or not m:
        return None
    month = int(m.group(1))
    half = "second" if "後半" in text or "后半" in text else "first"
    return {"year_index": year, "month": month, "half": half}


def for_date(year_index: int, month: int, half: str) -> list[dict]:
    """那天有哪些比赛（含 OP；调用方自己过滤）。"""
    out = []
    for r in load():
        t = r.get("career_time") or {}
        if t.get("year_index") == year_index and t.get("month") == month and t.get("half") == half:
            out.append(r)
    # 高等级排前面（G1 > G2 > G3 > OP），同级按距离、竞马场稳定排序
    out.sort(key=lambda r: (GRADE_RANK.get(r.get("grade"), 9), r.get("distance_m") or 0,
                            r.get("venue") or ""))
    return out


def aptitude_keys(race: dict) -> tuple[str | None, str | None]:
    """→ (场地资质键如「草地」, 距离资质键如「一哩」)。"""
    return SURFACE_CN.get(race.get("surface")), DIST_CN.get(race.get("distance_category"))


def label(race: dict) -> str:
    surface, dist = aptitude_keys(race)
    return (f"{race.get('source_name')} {race.get('grade')} "
            f"{surface or '?'} {race.get('distance_m')}m({dist or '?'}) {race.get('venue') or ''}")


def pick(candidates: list[dict], aptitude: dict | None, floor: str = "C",
         allow_op: bool = False) -> list[dict]:
    """按规则筛：跳过 OP（除非 allow_op）、场地与距离资质都要 ≥ floor。

    返回**按优先级排好**的列表（第一场就是该跑的）。目标赛（目标标记）由调用方前置，不在这里处理。
    """
    from app.core import aptitude as apt

    ok = []
    for r in candidates:
        if not allow_op and r.get("grade") == "OP":
            continue
        surface_key, dist_key = aptitude_keys(r)
        if aptitude:
            sur = (aptitude.get("surface") or {}).get(surface_key)
            dist = (aptitude.get("distance") or {}).get(dist_key)
            if not (apt.rank(sur) is not None and apt.rank(dist) is not None):
                continue          # 资质没读到 → 不敢跑
            if not (apt.at_least(sur, floor) and apt.at_least(dist, floor)):
                continue
        ok.append(r)
    return ok
