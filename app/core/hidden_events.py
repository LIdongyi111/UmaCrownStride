"""隐藏事件知识库（data/races/hidden_events.json）查询。

用户 2026-12-15：隐藏事件优先只在「已经决定要跑比赛」的回合里、选比赛卡时生效；
不改什么时候跑。当前局 北部玄駒 106803 → 基础角色 1068，使用 1068 的精确 race_id。
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(r"F:\UmaAuto")
DATA = ROOT / "data" / "races" / "hidden_events.json"

_cache: dict | None = None


def load() -> dict:
    global _cache
    if _cache is None:
        _cache = json.loads(DATA.read_text(encoding="utf-8"))
    return _cache


def for_uma(uma_id) -> dict | None:
    """按 6 位衣装 ID 的前 4 位（角色 ID）取隐藏事件条目。"""
    if uma_id is None:
        return None
    return (load().get("characters") or {}).get(str(uma_id)[:4])


def priority_race_ids(uma_id) -> set[str]:
    """该角色隐藏事件涉及的所有 race_id（当前日期再过滤），没有条目返回空集。"""
    entry = for_uma(uma_id)
    if not entry:
        return set()
    ids = entry.get("priority_race_ids")
    if ids:
        return set(ids)
    names = set(entry.get("races") or [])
    if not names:
        return set()
    from app.core import races

    return {r.get("race_id") for r in races.load() if r.get("source_name") in names}


def priority_races_on(uma_id, year_index: int, month: int, half: str) -> list[dict]:
    """某一天（year/month/half）里属于该角色隐藏事件比赛的场次。"""
    from app.core import races

    ids = priority_race_ids(uma_id)
    if not ids:
        return []
    return [r for r in races.for_date(year_index, month, half) if r.get("race_id") in ids]
