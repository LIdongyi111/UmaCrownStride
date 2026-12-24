"""统一运行时策略配置中心（桌面 UI 写入，自动育成全链路实时读取）。

落盘路径：`runtime/strategy_config.json`。
这样无论是桌面端一键启动，还是命令行直接跑 `tools/auto_loop.py` / `tools/execute_turn.py` /
`tools/do_race.py` / `tools/start_career.py`，都能共享同一份经过校验的策略与事件配置。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STRATEGY_PATH = ROOT / "runtime" / "strategy_config.json"

ALLOWED_SERVERS = ("cn", "tw")
ALLOWED_TP_REFILL = ("none", "bottle", "jewel")
ALLOWED_EVENT_POLICY = ("smart", "first", "manual_pause")
ALLOWED_MIN_APT = ("S", "A", "B", "C", "D", "E", "F", "G")
ALLOWED_SKILL_PT_MODE = ("record_only", "manual_pause")

DEFAULT_STRATEGY_CONFIG: dict[str, Any] = {
    "server": "cn",
    "scenario": "uaf",
    # --- 首页开局与连跑 ---
    "uma_id": "",
    "uma_name": "",
    "deck_index": 1,
    "borrow_card_id": "",
    "borrow_card_name": "",
    "init_deck": True,
    "init_apt": True,
    "loop_count": 1,
    "auto_settle": False,
    "save_screenshots": False,
    "tp_refill": "none",
    "tp_jewel_cap": 3,
    # --- 事件选择策略 ---
    "event_default_policy": "smart",
    "card_event_choices": {},
    # --- 粉丝目标与比赛策略 ---
    "fan_enabled": True,
    "g1_thresh": 100,
    "fallback_thresh": 70,
    "last_turn_must": True,
    "last_turn_window": 1,
    "skip_op": True,
    "hidden_priority": True,
    "min_apt": "C",
    # --- 商量、友人、闹钟与安全策略 ---
    "consult_margin": 20,
    "samples": 1,
    "skill_pt_mode": "record_only",
    "alarm_limit": 2,
    "friend_cap_train": True,
    "auto_blockers": True,
    # --- 蓝因子配置（传入 UmaAi 的 zhongMaBlueCount：[速, 耐, 力, 根, 智]） ---
    "blue_count": [18, 0, 0, 0, 0],
}


def _clamp_int(val: Any, lo: int, hi: int, default: int) -> int:
    try:
        n = int(round(float(val)))
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, n))


def normalize_strategy_config(raw: dict[str, Any] | None) -> dict[str, Any]:
    """对任意输入 dict 做字段归一化与越界保护，保证下游随时可安全读取。"""
    src = raw if isinstance(raw, dict) else {}
    cfg = dict(DEFAULT_STRATEGY_CONFIG)

    server = str(src.get("server") or cfg["server"]).strip().lower()
    cfg["server"] = server if server in ALLOWED_SERVERS else "cn"

    scenario = str(src.get("scenario") or cfg["scenario"]).strip()
    cfg["scenario"] = scenario or "uaf"

    cfg["uma_id"] = str(src.get("uma_id") or "").strip()
    cfg["uma_name"] = str(src.get("uma_name") or "").strip()
    cfg["deck_index"] = _clamp_int(src.get("deck_index"), 1, 10, 1)
    cfg["borrow_card_id"] = str(src.get("borrow_card_id") or "").strip()
    cfg["borrow_card_name"] = str(src.get("borrow_card_name") or "").strip()

    cfg["init_deck"] = bool(src.get("init_deck", True))
    cfg["init_apt"] = bool(src.get("init_apt", True))
    cfg["loop_count"] = _clamp_int(src.get("loop_count"), 1, 99, 1)
    cfg["auto_settle"] = bool(src.get("auto_settle", True))
    cfg["save_screenshots"] = bool(src.get("save_screenshots", False))

    tp = str(src.get("tp_refill") or "none").strip().lower()
    cfg["tp_refill"] = tp if tp in ALLOWED_TP_REFILL else "none"
    cfg["tp_jewel_cap"] = _clamp_int(src.get("tp_jewel_cap"), 0, 50, 3)

    ev_pol = str(src.get("event_default_policy") or "smart").strip().lower()
    if ev_pol == "reward_db":
        ev_pol = "smart"
    cfg["event_default_policy"] = ev_pol if ev_pol in ALLOWED_EVENT_POLICY else "smart"

    choices_out: dict[str, dict[str, int]] = {}
    raw_choices = src.get("card_event_choices")
    if isinstance(raw_choices, dict):
        for cid, ev_map in raw_choices.items():
            if not isinstance(ev_map, dict):
                continue
            clean_map: dict[str, int] = {}
            for ev_name, opt_val in ev_map.items():
                try:
                    opt_int = int(opt_val)
                except (TypeError, ValueError):
                    continue
                if 1 <= opt_int <= 5 and str(ev_name).strip():
                    clean_map[str(ev_name).strip()] = opt_int
            if clean_map:
                choices_out[str(cid).strip()] = clean_map
    cfg["card_event_choices"] = choices_out

    cfg["fan_enabled"] = bool(src.get("fan_enabled", True))
    cfg["g1_thresh"] = _clamp_int(src.get("g1_thresh"), 0, 300, 100)
    cfg["fallback_thresh"] = _clamp_int(src.get("fallback_thresh"), 0, 300, 70)
    cfg["last_turn_must"] = bool(src.get("last_turn_must", True))
    cfg["last_turn_window"] = _clamp_int(src.get("last_turn_window"), 1, 10, 1)
    cfg["skip_op"] = bool(src.get("skip_op", True))
    cfg["hidden_priority"] = bool(src.get("hidden_priority", True))

    min_apt = str(src.get("min_apt") or "C").strip().upper()
    cfg["min_apt"] = min_apt if min_apt in ALLOWED_MIN_APT else "C"

    cfg["consult_margin"] = _clamp_int(src.get("consult_margin"), 0, 200, 20)
    cfg["samples"] = _clamp_int(src.get("samples"), 1, 5, 1)

    pt_mode = str(src.get("skill_pt_mode") or "record_only").strip().lower()
    cfg["skill_pt_mode"] = pt_mode if pt_mode in ALLOWED_SKILL_PT_MODE else "record_only"

    cfg["alarm_limit"] = _clamp_int(src.get("alarm_limit"), 0, 10, 2)
    cfg["friend_cap_train"] = bool(src.get("friend_cap_train", True))
    cfg["auto_blockers"] = bool(src.get("auto_blockers", True))

    raw_blue = src.get("blue_count")
    if isinstance(raw_blue, (list, tuple)) and len(raw_blue) == 5:
        cfg["blue_count"] = [_clamp_int(v, 0, 18, 0) for v in raw_blue]
    else:
        cfg["blue_count"] = list(DEFAULT_STRATEGY_CONFIG["blue_count"])

    return cfg


def load_strategy_config(path: Path | str | None = None) -> dict[str, Any]:
    """读取 `runtime/strategy_config.json`（不存在或损坏时安全回退到默认配置）。"""
    p = Path(path or DEFAULT_STRATEGY_PATH)
    if not p.is_file():
        return dict(DEFAULT_STRATEGY_CONFIG)
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
        return normalize_strategy_config(raw if isinstance(raw, dict) else {})
    except Exception:
        return dict(DEFAULT_STRATEGY_CONFIG)


def save_strategy_config(payload: dict[str, Any], path: Path | str | None = None) -> dict[str, Any]:
    """原子写入 `runtime/strategy_config.json` 并返回归一化后的配置。"""
    p = Path(path or DEFAULT_STRATEGY_PATH)
    cfg = normalize_strategy_config(payload)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)
    return cfg


def extract_from_ui_state(ui_state: dict[str, Any] | None) -> dict[str, Any]:
    """把桌面端 `ui_state.json` 中当前激活的 Profile 翻译成后端 `strategy_config.json`。"""
    if not isinstance(ui_state, dict):
        return dict(DEFAULT_STRATEGY_CONFIG)

    profiles = ui_state.get("profiles") or []
    active_id = ui_state.get("activeProfileId")
    prof = next((p for p in profiles if isinstance(p, dict) and p.get("id") == active_id), None)
    if prof is None and profiles and isinstance(profiles[0], dict):
        prof = profiles[0]
    if prof is None:
        return dict(DEFAULT_STRATEGY_CONFIG)

    env = ui_state.get("env") or {}
    run = prof.get("run") or {}
    strat = prof.get("strategy") or {}
    adv = prof.get("advanced") or {}

    deck_slot = _clamp_int(prof.get("activeDeckSlot"), 1, 10, 1)
    deck_presets = prof.get("deckPresets") or {}
    preset = deck_presets.get(str(deck_slot)) or deck_presets.get(deck_slot) or {}
    cards = preset.get("cards") or []
    borrow_id = ""
    if isinstance(cards, list) and len(cards) >= 6 and isinstance(cards[5], dict):
        borrow_id = str(cards[5].get("cardId") or "").strip()

    ev_pol = strat.get("eventDefaultPolicy") or adv.get("eventPolicy") or "smart"
    if ev_pol == "reward_db":
        ev_pol = "smart"

    return normalize_strategy_config({
        "server": env.get("server") or "cn",
        "scenario": env.get("scenario") or "uaf",
        "uma_id": prof.get("umaId") or "",
        "uma_name": prof.get("umaName") or "",
        "deck_index": deck_slot,
        "borrow_card_id": borrow_id,
        "init_deck": run.get("initDeck", True),
        "init_apt": run.get("initApt", True),
        "loop_count": run.get("loopCount", 1),
        "auto_settle": run.get("autoSettle", True),
        "save_screenshots": run.get("saveScreenshots", False),
        "tp_refill": strat.get("tpRefill", "none"),
        "tp_jewel_cap": strat.get("tpJewelCap", 3),
        "event_default_policy": ev_pol,
        "card_event_choices": prof.get("cardEventChoices") or {},
        "fan_enabled": strat.get("fanEnabled", True),
        "g1_thresh": strat.get("g1Thresh", 100),
        "fallback_thresh": strat.get("fallbackThresh", 70),
        "last_turn_must": strat.get("lastTurnMust", True),
        "last_turn_window": strat.get("lastTurnWindow", 1),
        "skip_op": strat.get("skipOp", True),
        "hidden_priority": strat.get("hiddenPriority", True),
        "min_apt": strat.get("minApt", "C"),
        "consult_margin": strat.get("consultMargin", 20),
        "samples": strat.get("samples", 1),
        "skill_pt_mode": strat.get("skillPtMode", "record_only"),
        "alarm_limit": strat.get("alarmLimit", 2),
        "friend_cap_train": strat.get("friendCapTrain", True),
        "auto_blockers": strat.get("autoBlockers", True),
        "blue_count": prof.get("blueCount") if isinstance(prof.get("blueCount"), list) and len(prof.get("blueCount")) == 5 else list(DEFAULT_STRATEGY_CONFIG["blue_count"]),
    })
