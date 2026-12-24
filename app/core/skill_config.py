"""自动点技能配置中心（桌面 UI「AI 权重」板块与运行时全链路共用）。

落盘路径：`runtime/skill_config.json`。
同时可作为可选 `skill_config` 字段绑定保存在 `runtime/weight_presets.json` 的每个自定义配方内，
实现「切换权重配方 → 连带切换对应的技能优先级清单」。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SKILL_CONFIG_PATH = ROOT / "runtime" / "skill_config.json"

ALLOWED_PRIORITY_SORT = ("manual", "cheapest", "value")
ALLOWED_AUTO_FILL = ("value_per_pt", "cheapest_first", "none")
ALLOWED_DISTANCES = ("short", "mile", "middle", "long")
ALLOWED_STYLES = ("leader", "front", "betweener", "chaser")

DEFAULT_SKILL_CONFIG: dict[str, Any] = {
    "enabled": True,
    "buy_at_end": True,
    "dry_run": False,
    # --- 育成中途触发 ---
    "mid_career_enabled": False,
    "mid_career_turns": [12, 36, 60],
    "mid_career_before_race_pt": 600,
    "mid_career_min_discount": 20,
    "mid_career_reserve_pt": 150,
    "max_mid_buys_per_trigger": 3,
    # --- 四档优先级清单 ---
    "must_buy": [],
    "priority_buy": [],
    "blacklist": [],
    # --- 价格/性价比与过滤 ---
    "priority_sort_mode": "cheapest",
    "auto_fill_mode": "cheapest_first",
    "bundle_lower_for_upper": True,
    "filter_by_aptitude": True,
    "preferred_distances": [],
    "preferred_styles": [],
    "min_eval_value_ratio": 0.0,
}


def _clamp_int(val: Any, lo: int, hi: int, default: int) -> int:
    try:
        n = int(round(float(val)))
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, n))


def _clamp_float(val: Any, lo: float, hi: float, default: float) -> float:
    try:
        n = float(val)
    except (TypeError, ValueError):
        return default
    return round(max(lo, min(hi, n)), 4)


def _clean_name_list(raw: Any, *, max_items: int = 200) -> list[str]:
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for item in raw:
        s = str(item or "").strip()
        if s and s not in seen:
            seen.add(s)
            out.append(s)
            if len(out) >= max_items:
                break
    return out


def _clean_turns(raw: Any) -> list[int]:
    if isinstance(raw, str):
        parts = [p.strip() for p in raw.replace("，", ",").split(",") if p.strip()]
    elif isinstance(raw, list):
        parts = raw
    else:
        return list(DEFAULT_SKILL_CONFIG["mid_career_turns"])
    out: list[int] = []
    seen: set[int] = set()
    for p in parts:
        try:
            t = int(round(float(p)))
        except (TypeError, ValueError):
            continue
        if 1 <= t <= 77 and t not in seen:
            seen.add(t)
            out.append(t)
    out.sort()
    return out[:20]


def normalize_skill_config(raw: dict[str, Any] | None) -> dict[str, Any]:
    """对任意输入 dict 做完整归一化与互斥去重（同一技能不会同时出现在必点/优先/黑名单）。"""
    src = raw if isinstance(raw, dict) else {}
    cfg = dict(DEFAULT_SKILL_CONFIG)

    cfg["enabled"] = bool(src.get("enabled", True))
    cfg["buy_at_end"] = bool(src.get("buy_at_end", True))
    cfg["dry_run"] = bool(src.get("dry_run", False))

    cfg["mid_career_enabled"] = bool(src.get("mid_career_enabled", False))
    if "mid_career_turns" in src:
        cfg["mid_career_turns"] = _clean_turns(src.get("mid_career_turns"))
    else:
        cfg["mid_career_turns"] = list(DEFAULT_SKILL_CONFIG["mid_career_turns"])
    cfg["mid_career_before_race_pt"] = _clamp_int(src.get("mid_career_before_race_pt"), 0, 5000, 600)
    cfg["mid_career_min_discount"] = _clamp_int(src.get("mid_career_min_discount"), 0, 40, 20)
    cfg["mid_career_reserve_pt"] = _clamp_int(src.get("mid_career_reserve_pt"), 0, 2000, 150)
    cfg["max_mid_buys_per_trigger"] = _clamp_int(src.get("max_mid_buys_per_trigger"), 1, 20, 3)

    # 互斥清洗：黑名单 > 必点 > 优先（若同技能重复配置，保留最高明确意图）
    blacklist = _clean_name_list(src.get("blacklist"))
    bl_set = set(blacklist)
    must_buy = [x for x in _clean_name_list(src.get("must_buy")) if x not in bl_set]
    must_set = set(must_buy)
    priority_buy = [x for x in _clean_name_list(src.get("priority_buy")) if x not in bl_set and x not in must_set]

    cfg["must_buy"] = must_buy
    cfg["priority_buy"] = priority_buy
    cfg["blacklist"] = blacklist

    psort = str(src.get("priority_sort_mode") or "cheapest").strip().lower()
    cfg["priority_sort_mode"] = psort if psort in ALLOWED_PRIORITY_SORT else "cheapest"

    afill = str(src.get("auto_fill_mode") or "cheapest_first").strip().lower()
    cfg["auto_fill_mode"] = afill if afill in ALLOWED_AUTO_FILL else "cheapest_first"

    cfg["bundle_lower_for_upper"] = bool(src.get("bundle_lower_for_upper", True))
    cfg["filter_by_aptitude"] = bool(src.get("filter_by_aptitude", True))

    raw_dists = src.get("preferred_distances")
    cfg["preferred_distances"] = [
        str(x).strip().lower()
        for x in (raw_dists if isinstance(raw_dists, list) else [])
        if str(x).strip().lower() in ALLOWED_DISTANCES
    ]
    raw_styles = src.get("preferred_styles")
    cfg["preferred_styles"] = [
        str(x).strip().lower()
        for x in (raw_styles if isinstance(raw_styles, list) else [])
        if str(x).strip().lower() in ALLOWED_STYLES
    ]
    cfg["min_eval_value_ratio"] = _clamp_float(src.get("min_eval_value_ratio"), 0.0, 20.0, 0.0)
    return cfg


def load_skill_config(path: Path | str | None = None) -> dict[str, Any]:
    p = Path(path or DEFAULT_SKILL_CONFIG_PATH)
    if not p.is_file():
        return normalize_skill_config({})
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
        return normalize_skill_config(raw if isinstance(raw, dict) else {})
    except Exception:
        return normalize_skill_config({})


def save_skill_config(payload: dict[str, Any], path: Path | str | None = None) -> dict[str, Any]:
    p = Path(path or DEFAULT_SKILL_CONFIG_PATH)
    cfg = normalize_skill_config(payload)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)
    return cfg
